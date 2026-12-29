"""The blueprint registry (ADR-086, bp1): catalog shape, composed draft models, deterministic
cross-checks (run on the real local executor) and subject neutrality."""

from __future__ import annotations

import re
from pathlib import Path
from typing import get_args

import pytest
from pydantic import ValidationError

from app.assessment.blueprints import (
    BLUEPRINTS,
    BLUEPRINTS_BY_ID,
    QuestionBlueprint,
    carries_stimulus,
    check_code_completion,
    check_code_debugging,
    check_code_runs,
    check_code_trace_mcq,
    check_code_trace_text,
    check_code_trace_tf,
    compose_draft_model,
    get_blueprint,
    offerable_blueprints,
)
from app.assessment.catalog import SUBJECTS
from app.assessment.specs import Unmarkable, plan_for_blueprint
from app.domain.drafts import TaxonomyClaim
from app.responses.base import ResponseKind
from app.stimuli.schema import StimulusKind
from graders import get_executor, get_grader

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def executor():
    return get_executor()


# --- catalog -------------------------------------------------------------------------------


def test_the_catalog_is_the_plan_table() -> None:
    assert len(BLUEPRINTS) == 29
    assert len(BLUEPRINTS_BY_ID) == 29
    # Writing code from a blank editor was removed (ADR-087); only starter-code types remain.
    assert "code_writing" not in BLUEPRINTS_BY_ID
    stimuli, responses = set(get_args(StimulusKind)), set(get_args(ResponseKind))
    for bp in BLUEPRINTS:
        assert bp.stimulus in stimuli and bp.response in responses, bp.id
        assert bp.label and bp.when_to_use and bp.verified_by, bp.id
        assert (bp.mode == "programmatic") == bp.id.startswith("prog_"), bp.id
    assert {bp.stimulus for bp in BLUEPRINTS} == stimuli
    assert {bp.response for bp in BLUEPRINTS} == responses
    assert get_blueprint("code_parsons").options["allow_indent"] is True
    assert get_blueprint("text_ordering").options["allow_indent"] is False
    with pytest.raises(KeyError):
        get_blueprint("free_form")
    assert offerable_blueprints() == list(BLUEPRINTS)


def test_execution_blueprints_declare_their_cross_checks() -> None:
    expected = {
        "code_trace_text": check_code_trace_text,
        "code_trace_mcq": check_code_trace_mcq,
        "code_trace_tf": check_code_trace_tf,
        "code_analysis_mcq": check_code_runs,
        "code_completion": check_code_completion,
        "code_debugging": check_code_debugging,
    }
    for bp in BLUEPRINTS:
        assert bp.cross_checks == ((expected[bp.id],) if bp.id in expected else ()), bp.id


# --- composed draft models (acceptance criterion 1) ------------------------------------------

STIMULI = {
    "code": {"source": "print(1)"},
    "diagram": {"source": "flowchart TD\n  A --> B", "alt": "A to B"},
    "chart": {
        "chart": {
            "type": "bar",
            "data": {"labels": ["a"], "datasets": [{"label": "n", "data": [1]}]},
        },
        "alt": "a is 1",
    },
    "table": {"columns": ["x"], "rows": [["1"]], "alt": "one cell"},
    "svg": {"file": "1/" + "a" * 64 + ".svg", "alt": "a curve"},
}


def response_fields(bp: QuestionBlueprint) -> dict:
    if bp.response == "multiple_choice":
        return {"options": ["1", "2"], "correct_option_index": 0}
    if bp.response == "multiple_select":
        return {"options": ["1", "2", "3"], "correct_option_indices": [0, 2]}
    if bp.response == "true_false":
        return {"correct_answer": True}
    if bp.response == "short_text":
        return {"expected": "1"}
    if bp.response == "numeric":
        return {"value": 6, "unit": "", "calculation": "2*3"}
    if bp.response == "equation":
        return {"expected": "n*(n-1)/2", "variables": ["n"]}
    if bp.response == "ordering":
        indent = {"indent": 0} if bp.options.get("allow_indent") else {}
        return {
            "blocks": [
                {"id": "a", "text": "x = 1", **indent},
                {"id": "b", "text": "y = x", **indent},
            ],
            "correct_order": ["a", "b"],
        }
    return {"reference_solution": "x = 1", "tests": [{"assert": "assert x == 1"}]}


def sample(bp: QuestionBlueprint) -> dict:
    draft = {"topic_id": 1, "subtopic_ids": [2], "prompt": "Q?", "explanation": "Because."}
    if carries_stimulus(bp):
        draft["stimulus"] = STIMULI[bp.stimulus]
    return {**draft, **response_fields(bp)}


@pytest.mark.parametrize("bp", BLUEPRINTS, ids=lambda bp: bp.id)
def test_every_blueprint_composes_a_valid_draft_model(bp: QuestionBlueprint) -> None:
    model = compose_draft_model(bp)
    assert issubclass(model, TaxonomyClaim)
    assert compose_draft_model(bp) is model  # cached
    fields = list(model.model_fields)
    assert fields[:3] == ["topic_id", "subtopic_ids", "prompt"]
    assert fields[-1] == "explanation"
    assert ("stimulus" in fields) == carries_stimulus(bp)
    assert model.model_json_schema()["type"] == "object"
    draft = model.model_validate(sample(bp))
    if carries_stimulus(bp):
        assert draft.stimulus.kind == bp.stimulus
        with pytest.raises(ValidationError):  # typed to exactly this blueprint's stimulus
            other = "table" if bp.stimulus != "table" else "code"
            model.model_validate({**sample(bp), "stimulus": {"kind": other, **STIMULI[other]}})
    # A draft is plan-able by the blueprint's response once stored.
    plan = plan_for_blueprint(bp.id, draft.model_dump(mode="json", by_alias=True))
    assert get_grader(plan.capability).check_spec(plan.spec) == []


def test_stimulus_placement_follows_the_plan() -> None:
    assert not carries_stimulus(get_blueprint("text_mcq"))
    assert carries_stimulus(get_blueprint("prog_svg_mcq"))
    assert "stimulus" in compose_draft_model(get_blueprint("prog_svg_numeric")).model_fields
    code_debugging = compose_draft_model(get_blueprint("code_debugging")).model_fields
    assert "starter_code" not in code_debugging and "stimulus" in code_debugging


def test_composed_models_enforce_response_invariants() -> None:
    mcq = compose_draft_model(get_blueprint("text_mcq"))
    with pytest.raises(ValidationError, match="correct_option_index must refer"):
        mcq.model_validate({**sample(get_blueprint("text_mcq")), "correct_option_index": 5})
    ordering = compose_draft_model(get_blueprint("text_ordering"))
    with pytest.raises(ValidationError, match="unknown block ids"):
        ordering.model_validate(
            {**sample(get_blueprint("text_ordering")), "correct_order": ["a", "z"]}
        )
    multi = compose_draft_model(get_blueprint("text_multi_select"))
    with pytest.raises(ValidationError, match="twice"):
        multi.model_validate(
            {**sample(get_blueprint("text_multi_select")), "correct_option_indices": [0, 0]}
        )
    numeric = compose_draft_model(get_blueprint("text_numeric"))
    with pytest.raises(ValidationError, match="absolute_tolerance"):
        numeric.model_validate(
            {**sample(get_blueprint("text_numeric")), "value": 0, "calculation": "0"}
        )


def test_plan_for_an_unknown_blueprint_is_unmarkable() -> None:
    with pytest.raises(Unmarkable):
        plan_for_blueprint("nope", {})


# --- cross-checks (acceptance criterion 3) ------------------------------------------------


def code(source: str) -> dict:
    return {"kind": "code", "language": "python", "source": source}


def passed(checks) -> dict[str, bool]:
    return {check.name: check.passed for check in checks}


def test_code_trace_text(executor) -> None:
    good = {"stimulus": code("print(2 + 3)\nprint('ok')"), "expected": "5\nok"}
    assert passed(check_code_trace_text(good, executor)) == {"code_trace_output_verified": True}
    wrong = {**good, "expected": "5\nOK"}
    [check] = check_code_trace_text(wrong, executor)
    assert not check.passed and "'5\\nok'" in check.evidence
    crash = {**good, "stimulus": code("print(1 / 0)")}
    [check] = check_code_trace_text(crash, executor)
    assert not check.passed and "ZeroDivisionError" in check.evidence


def test_code_trace_mcq_catches_a_wrong_key_and_a_distractor_collision(executor) -> None:
    good = {
        "stimulus": code("xs = [1, 2, 3]\nprint(sum(xs) * 2)"),
        "options": ["6", "12", "123", "9"],
        "correct_option_index": 1,
    }
    assert all(passed(check_code_trace_mcq(good, executor)).values())
    wrong_key = {**good, "correct_option_index": 0}
    # The key "6" is not printed; the printed "12" is now a distractor, which also fails.
    assert passed(check_code_trace_mcq(wrong_key, executor)) == {
        "code_trace_key_verified": False,
        "code_trace_no_distractor_collision": False,
    }
    no_match = {**good, "options": ["6", "13", "123", "9"], "correct_option_index": 1}
    assert passed(check_code_trace_mcq(no_match, executor)) == {
        "code_trace_key_verified": False,
        "code_trace_no_distractor_collision": True,
    }
    collision = {**good, "options": ["6", "12", "12 ", "9"]}
    result = passed(check_code_trace_mcq(collision, executor))
    assert result == {
        "code_trace_key_verified": True,
        "code_trace_no_distractor_collision": False,
    }


def test_code_trace_tf(executor) -> None:
    good = {"stimulus": code("print(3 > 2)"), "correct_answer": True}
    assert all(passed(check_code_trace_tf(good, executor)).values())
    assert not any(
        passed(check_code_trace_tf({**good, "correct_answer": False}, executor)).values()
    )
    other = {**good, "stimulus": code("print('yes')")}
    assert not any(passed(check_code_trace_tf(other, executor)).values())


def test_code_runs(executor) -> None:
    assert all(passed(check_code_runs({"stimulus": code("x = 1")}, executor)).values())
    assert not any(
        passed(check_code_runs({"stimulus": code("raise ValueError")}, executor)).values()
    )
    assert not any(passed(check_code_runs({"stimulus": code("def f(:")}, executor)).values())
    assert not any(passed(check_code_runs({}, executor)).values())
    # Non-Python stimuli (pseudocode, C, Java, ...) are displayed without running.
    pseudo = {"stimulus": {"kind": "code", "language": "pseudocode", "source": "FOR i <- 1 TO n"}}
    [check] = check_code_runs(pseudo, executor)
    assert check.passed and "without running" in (check.detail or "")
    c_code = {"stimulus": {"kind": "code", "language": "c", "source": "int main() { return 0; }"}}
    assert all(passed(check_code_runs(c_code, executor)).values())
    blank_pseudo = {"stimulus": {"kind": "code", "language": "pseudocode", "source": "   "}}
    assert not any(passed(check_code_runs(blank_pseudo, executor)).values())


def test_code_completion_catches_a_stub_equal_to_the_reference(executor) -> None:
    reference = "def area(w, h):\n    return w * h\n"
    good = {"stimulus": code("def area(w, h):\n    return ___\n"), "reference_solution": reference}
    assert all(passed(check_code_completion(good, executor)).values())
    same = {**good, "stimulus": code("def area(w, h):\n    # the product\n    return w * h\n")}
    [check] = check_code_completion(same, executor)
    assert not check.passed and "is the reference" in check.evidence
    no_blank = {**good, "stimulus": code("def area(w, h):\n    return w + h\n")}
    [check] = check_code_completion(no_blank, executor)
    assert not check.passed and "no visible blank" in check.evidence


def test_code_debugging_catches_starter_code_that_passes_the_tests(executor) -> None:
    tests = [{"assert": "assert largest([3, 9, 2]) == 9"}, {"assert": "assert largest([-5]) == -5"}]
    buggy = (
        "def largest(xs):\n"
        "    best = 0\n"
        "    for x in xs:\n"
        "        best = max(best, x)\n"
        "    return best\n"
    )
    good = {"stimulus": code(buggy), "tests": tests}
    assert all(passed(check_code_debugging(good, executor)).values())
    fixed = "def largest(xs):\n    return max(xs)\n"
    [check] = check_code_debugging({**good, "stimulus": code(fixed)}, executor)
    assert not check.passed and "passes every test" in check.evidence
    [check] = check_code_debugging({**good, "stimulus": code("def largest(:")}, executor)
    assert not check.passed
    [check] = check_code_debugging({**good, "tests": []}, executor)
    assert not check.passed


# --- subject neutrality (acceptance criterion 5) ------------------------------------------

#: ``python`` is deliberately not banned: it is a runtime language the contract names
#: (``CodeStimulus.language``, ``code.python.tests``), not a subject.
SUBJECT_WORDS = (
    "physics",
    "biology",
    "chemistry",
    "statistics",
    "economics",
    "mathematics",
    "calculus",
    "algebra",
    "machine learning",
    "data science",
    "data structures",
    "discrete math",
    "operating systems",
    "computer architecture",
    "databases",
    "networking",
    "software engineering",
    "artificial intelligence",
    "genetics",
    "finance",
    "dijkstra",
    "cidr",
    "subnet",
)


def neutral_files() -> list[Path]:
    files = sorted((ROOT / "app" / "stimuli").rglob("*.py"))
    files += sorted((ROOT / "app" / "responses").rglob("*.py"))
    files.append(ROOT / "app" / "assessment" / "blueprints.py")
    return files


def test_stimuli_responses_and_blueprints_name_no_subject_or_preset() -> None:
    files = neutral_files()
    assert len(files) >= 16
    banned = {preset.id for preset in SUBJECTS if preset.id != "custom"} | set(SUBJECT_WORDS)
    found = []
    for path in files:
        text = path.read_text(encoding="utf-8").lower()
        for word in banned:
            if re.search(rf"\b{re.escape(word.lower())}\b", text):
                found.append(f"{path.relative_to(ROOT).as_posix()}: {word}")
    assert found == []


def test_code_stimuli_get_code_rules_and_visual_stimuli_get_figure_rules() -> None:
    """A code stimulus is not a figure: the figure rules made the model write "the figure
    above" and copy the expected output into comments (ADR-087 follow-up)."""
    from app.generation.prompts import blueprint_instruction

    for bp in BLUEPRINTS:
        text = blueprint_instruction(bp)
        if bp.stimulus == "code":
            assert "the figure" not in text.lower(), bp.id
            assert 'refer to it as "the code"' in text, bp.id
        elif bp.stimulus in ("diagram", "chart", "table"):
            assert "must read the figure" in text, bp.id


def test_the_system_prompt_follows_the_blueprint_not_the_course() -> None:
    """A course with every type enabled must not hand one blueprint another's field rules:
    option rules leaked "Option A" into code-completion explanations, the legacy `figure` /
    `code` fields contradicted `stimulus`, and math rules reached code questions."""
    from types import SimpleNamespace

    from app.generation.principles import common_system
    from app.subjects.profile import profile_for

    every_type = profile_for(
        SimpleNamespace(
            id=1,
            name="Intro",
            owner_id=1,
            subject="intro_python",
            question_types=["multiple_choice", "numeric_response", "equation_response"],
            allowed_blueprints=[bp.id for bp in BLUEPRINTS],
        )
    )
    for bp in BLUEPRINTS:
        text = common_system(every_type, bp)
        options = bp.response in ("multiple_choice", "multiple_select")
        assert ("Name an option only as Option A" in text) == options, bp.id
        assert ("why each other option is wrong" in text) == options, bp.id
        math = bp.response in ("numeric", "equation")
        assert ("units as $...$ math" in text) == math, bp.id
        assert "`figure` field" not in text, bp.id
        assert "has a `code` field" not in text, bp.id
        assert ("sees the code in `stimulus`" in text) == (bp.stimulus == "code"), bp.id
        drawn = bp.stimulus in ("diagram", "chart", "table")
        assert ("only in `stimulus`; the app draws it" in text) == drawn, bp.id

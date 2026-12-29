"""Question blueprints (ADR-086): the fixed catalog of legal ``Stimulus x Response x Mode``.

Every assessment item is one registered blueprint. A blueprint names what the student reads
(:mod:`app.stimuli`), how they answer and are graded (:mod:`app.responses`), how the item is
generated (``direct``: one structured call; ``programmatic``: a seeded program that emits
copies), and the deterministic cross-checks that tie the stimulus to the answer key. The LLM
never invents a combination: only :data:`BLUEPRINTS` are legal.

Subject-neutral by rule (``tests/test_blueprints.py`` scans this module): courses get their
richness from their material, not from branches here.

Cross-checks run code through the one shared executor (``graders.get_executor()``); an
executor that cannot run code at all raises ``graders.ExecutorError``, which callers must not
record as a failing check (it says nothing about the question).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import cache
from typing import Any, Literal

from pydantic import Field, create_model, model_validator

from app.domain.drafts import TaxonomyClaim
from app.domain.enums import QuestionType
from app.domain.questions import QuestionCheck
from app.responses import get_response
from app.responses.base import ResponseKind, make_check
from app.responses.code_editor import BLANK_MARKER, parse_tests, parses, same_code
from app.stimuli.schema import STIMULUS_MODELS, StimulusKind
from graders.executors.base import Executor, RunResult
from graders.python import EVIDENCE_LIMIT, normalize_output, run_python, run_tests

GenerationMode = Literal["direct", "programmatic"]
BlueprintGroup = Literal["quick", "code", "maths", "visual", "programmatic"]

CrossCheck = Callable[[dict[str, Any], Executor], list[QuestionCheck]]


@dataclass(frozen=True)
class QuestionBlueprint:
    id: str
    label: str
    group: BlueprintGroup
    stimulus: StimulusKind
    response: ResponseKind
    mode: GenerationMode
    cross_checks: tuple[CrossCheck, ...] = ()
    #: Fixed renderer & authoring rules injected into the generator prompt.
    rules: str = ""
    #: Plain-English guidance for the Course Designer LLM on when to pick this blueprint.
    when_to_use: str = ""
    #: Plain-English summary of what deterministic verification guarantees.
    verified_by: str = ""
    #: Response config overrides (``allow_indent``, ``code_language``, ``normalizer``).
    #: Excluded from hashing so a blueprint stays hashable.
    options: Mapping[str, Any] = field(default_factory=dict, hash=False, compare=False)


# --- cross-checks ----------------------------------------------------------------------------


def _timeout() -> float:
    from app.config import get_settings

    return get_settings().validation_timeout_seconds


def _stimulus_source(content: dict) -> str | None:
    stimulus = content.get("stimulus")
    source = stimulus.get("source") if isinstance(stimulus, dict) else None
    return source if isinstance(source, str) and source.strip() else None


def _stimulus_language(content: dict) -> str:
    stimulus = content.get("stimulus")
    language = stimulus.get("language") if isinstance(stimulus, dict) else None
    return language.strip().lower() if isinstance(language, str) and language.strip() else "python"


def _clean(text: str) -> str:
    """Output as compared with an answer: line endings normalized, outer whitespace trimmed."""
    return normalize_output(text).strip()


def _failure(result: RunResult) -> str | None:
    """Why a run did not finish cleanly, or ``None`` when it did."""
    if result.timed_out:
        return "Execution timed out."
    if result.exit_code != 0:
        return f"Exited with code {result.exit_code}. {result.stderr}".strip()[:EVIDENCE_LIMIT]
    return None


def _run_stimulus(
    name: str, detail: str, content: dict, executor: Executor
) -> tuple[RunResult | None, QuestionCheck | None]:
    """Run the code stimulus; a failing check instead when it is missing, unparseable or
    does not exit cleanly."""
    source = _stimulus_source(content)
    if source is None:
        return None, make_check(name, False, detail, "No code stimulus is stored.")
    if not parses(source):
        return None, make_check(name, False, detail, "The code stimulus does not parse.")
    result = run_python(executor, source, "", _timeout())
    failure = _failure(result)
    if failure is not None:
        return None, make_check(name, False, detail, failure)
    return result, None


def check_code_trace_text(content: dict[str, Any], executor: Executor) -> list[QuestionCheck]:
    """The stored ``expected`` is exactly what the code prints."""
    name, detail = "code_trace_output_verified", "Expected output is what the code prints"
    result, failed = _run_stimulus(name, detail, content, executor)
    if failed is not None:
        return [failed]
    expected = content.get("expected")
    if not isinstance(expected, str):
        return [make_check(name, False, detail, "No expected output is stored.")]
    printed = normalize_output(result.stdout)
    if printed == normalize_output(expected):
        return [make_check(name, True, detail)]
    evidence = f"expected {normalize_output(expected)!r}, the code prints {printed!r}."
    return [make_check(name, False, detail, evidence[:EVIDENCE_LIMIT])]


def check_code_trace_mcq(content: dict[str, Any], executor: Executor) -> list[QuestionCheck]:
    """The code prints the correct option, and no distractor is what it prints."""
    key_name, key_detail = "code_trace_key_verified", "The correct option is what the code prints"
    collide_name = "code_trace_no_distractor_collision"
    collide_detail = "No distractor is what the code prints"
    result, failed = _run_stimulus(key_name, key_detail, content, executor)
    if failed is not None:
        return [failed]
    options = content.get("options")
    index = content.get("correct_option_index")
    if (
        not isinstance(options, list)
        or not isinstance(index, int)
        or isinstance(index, bool)
        or not 0 <= index < len(options)
    ):
        return [make_check(key_name, False, key_detail, "No valid correct option is stored.")]
    printed = _clean(result.stdout)
    texts = [_clean(str(option)) for option in options]
    key_ok = texts[index] == printed
    colliding = [i for i, text in enumerate(texts) if i != index and text == printed]
    return [
        make_check(
            key_name,
            key_ok,
            key_detail,
            None if key_ok else f"option {index} is {texts[index]!r}; the code prints {printed!r}.",
        ),
        make_check(
            collide_name,
            not colliding,
            collide_detail,
            f"option(s) {colliding} also equal the printed output {printed!r}."
            if colliding
            else None,
        ),
    ]


def check_code_trace_tf(content: dict[str, Any], executor: Executor) -> list[QuestionCheck]:
    """The code prints ``True`` or ``False``, and that is the stored ``correct_answer``."""
    name, detail = "code_trace_truth_verified", "The code prints the stored truth value"
    result, failed = _run_stimulus(name, detail, content, executor)
    if failed is not None:
        return [failed]
    printed = result.stdout.strip().lower()
    if printed not in ("true", "false"):
        return [make_check(name, False, detail, f"The code prints {printed!r}, not True/False.")]
    expected = content.get("correct_answer")
    if not isinstance(expected, bool):
        return [make_check(name, False, detail, "No correct_answer is stored.")]
    ok = (printed == "true") == expected
    evidence = None if ok else f"correct_answer is {expected} but the code prints {printed}."
    return [make_check(name, ok, detail, evidence)]


def check_code_runs(content: dict[str, Any], executor: Executor) -> list[QuestionCheck]:
    """Python code parses and exits cleanly within the timeout; non-Python code (pseudocode,
    C, Java, SQL, ...) is displayed without running (see ``app.curriculum.capabilities``)."""
    name, detail = "code_runs_cleanly", "The code runs to completion"
    source = _stimulus_source(content)
    if source is None:
        return [make_check(name, False, detail, "No code stimulus is stored.")]
    language = _stimulus_language(content)
    if language != "python":
        return [
            make_check(
                name,
                True,
                "Non-Python code is displayed without running",
                f"Language is {language!r}; only Python code is executed.",
            )
        ]
    _, failed = _run_stimulus(name, detail, content, executor)
    return [failed if failed is not None else make_check(name, True, detail)]


def check_code_completion(content: dict[str, Any], executor: Executor) -> list[QuestionCheck]:
    """The starter (the code stimulus) has a visible blank and is not the reference."""
    del executor
    name, detail = "completion_starter_incomplete", "Starter code leaves something to complete"
    source = _stimulus_source(content)
    reference = content.get("reference_solution")
    if source is None:
        return [make_check(name, False, detail, "No starter code is stored.")]
    has_blank = bool(BLANK_MARKER.search(source))
    is_reference = isinstance(reference, str) and same_code(source, reference)
    ok = has_blank and not is_reference
    evidence = None
    if is_reference:
        evidence = "The starter code is the reference solution."
    elif not has_blank:
        evidence = "The starter code has no visible blank (___, ..., pass, or a # TODO line)."
    return [make_check(name, ok, detail, evidence)]


def check_code_debugging(content: dict[str, Any], executor: Executor) -> list[QuestionCheck]:
    """The buggy starter parses and fails at least one test (``gradable`` proves the
    reference passes them all)."""
    name, detail = "debug_starter_fails_a_test", "The buggy code fails at least one test"
    source = _stimulus_source(content)
    if source is None:
        return [make_check(name, False, detail, "No buggy code is stored.")]
    if not parses(source):
        return [make_check(name, False, detail, "The buggy code does not parse.")]
    cases = parse_tests(content.get("tests"))
    if cases is None:
        return [make_check(name, False, detail, "No usable test cases are stored.")]
    outcome = run_tests(executor, source, cases, _timeout())
    fails = outcome.passed_count < outcome.total or outcome.timed_out
    evidence = outcome.evidence if fails else "The buggy code passes every test."
    return [make_check(name, fails, detail, evidence)]


# --- catalog ---------------------------------------------------------------------------------

_CODE_RULE = (
    "The stimulus is a short, self-contained program a student can trace by hand. It reads no "
    "input, uses no randomness, clock or files, and runs to completion."
)
_DIAGRAM_RULE = (
    "The stimulus is Mermaid source (flowchart, sequenceDiagram, classDiagram, erDiagram, "
    "mindmap or timeline). Give every node a plain id and put label text in double quotes. "
    "alt describes the diagram fully in words."
)
_CHART_RULE = (
    "The stimulus is a Chart.js chart as data only (bar, line, pie, doughnut or scatter): one "
    "number per label in every dataset; scatter points are {x, y}. alt states every value."
)
_TABLE_RULE = (
    "The stimulus is a rectangular table: every column has a header and every row has exactly "
    "one cell per column. alt summarises what the table shows."
)
_CALC_RULE = "Write calculation as one arithmetic expression that computes value from the givens."
_PROGRAM_RULE = (
    "Write a generate(seed) program that computes every copy from its own data: the answer key "
    "is computed, never typed."
)


def _bp(
    id: str,
    label: str,
    group: BlueprintGroup,
    stimulus: StimulusKind,
    response: ResponseKind,
    mode: GenerationMode,
    *,
    when: str,
    verified: str,
    rules: str = "",
    checks: tuple[CrossCheck, ...] = (),
    options: Mapping[str, Any] | None = None,
) -> QuestionBlueprint:
    return QuestionBlueprint(
        id=id,
        label=label,
        group=group,
        stimulus=stimulus,
        response=response,
        mode=mode,
        cross_checks=checks,
        rules=rules,
        when_to_use=when,
        verified_by=verified,
        options=dict(options or {}),
    )


_PY = {"code_language": "python"}

BLUEPRINTS: tuple[QuestionBlueprint, ...] = (
    # --- quick: prompt text only ---
    _bp("text_mcq", "Multiple choice", "quick", "none", "multiple_choice", "direct",
        when="A concept with one clearly right answer and plausible misconceptions.",
        verified="Options are distinct, the key is a valid index, an explanation exists."),
    _bp("text_multi_select", "Select all that apply", "quick", "none", "multiple_select",
        "direct",
        when="Several independent statements, more than one of which is correct.",
        verified="Options are distinct, at least one valid correct index, an explanation exists."),
    _bp("text_tf", "True or false", "quick", "none", "true_false", "direct",
        when="A single precise claim that is definitely true or definitely false.",
        verified="A boolean key and an explanation exist."),
    _bp("text_short", "Short answer", "quick", "none", "short_text", "direct",
        when="A term, value or short token sequence with one unambiguous written form.",
        verified="A non-empty expected answer and a known normalizer."),
    _bp("text_numeric", "Numeric answer", "maths", "none", "numeric", "direct",
        rules=_CALC_RULE,
        when="A quantity worked out from values stated in the prompt.",
        verified="The key equals its own calculation; the prompt does not state the answer."),
    _bp("text_equation", "Expression answer", "maths", "none", "equation", "direct",
        when="A formula or relation the student derives, graded by equivalence.",
        verified="The expected expression is valid and the prompt does not state it."),
    _bp("text_ordering", "Order the steps", "quick", "none", "ordering", "direct",
        options={"allow_indent": False},
        when="The steps of a procedure, process or protocol in their correct order.",
        verified="Every step is used exactly once in the correct order."),
    # --- code ---
    _bp("code_parsons", "Arrange the code", "code", "none", "ordering", "direct",
        options={"allow_indent": True, **_PY},
        when="Assembling a short program from its lines, indentation included.",
        verified="Every block is used once and the reconstructed program compiles."),
    _bp("code_trace_text", "Predict the output", "code", "code", "short_text", "direct",
        rules=_CODE_RULE + " expected is exactly what the program prints.",
        checks=(check_code_trace_text,), options={"normalizer": "exact", **_PY},
        when="Tracing a program by hand to predict its exact output.",
        verified="Running the code prints exactly the expected output."),
    _bp("code_trace_mcq", "Predict the output (choice)", "code", "code", "multiple_choice",
        "direct",
        rules=_CODE_RULE + " Each option is a possible printed output; only one is printed.",
        checks=(check_code_trace_mcq,), options=_PY,
        when="Tracing a program where the plausible wrong outputs are informative.",
        verified="Running the code prints the correct option and none of the distractors."),
    _bp("code_trace_tf", "Predict the result (true/false)", "code", "code", "true_false",
        "direct",
        rules=_CODE_RULE + " The program prints exactly True or False.",
        checks=(check_code_trace_tf,), options=_PY,
        when="Deciding whether a program's printed condition holds.",
        verified="Running the code prints True or False, matching the key."),
    _bp("code_analysis_mcq", "Analyse the code", "code", "code", "multiple_choice", "direct",
        rules=_CODE_RULE + " For non-Python courses, set stimulus.language to the course's "
        "language or 'pseudocode' (only Python is executed).",
        checks=(check_code_runs,), options=_PY,
        when="Reasoning about a program's behaviour, cost or design rather than its output.",
        verified="Python code parses and runs cleanly; non-Python code is displayed without "
        "running; the conceptual key is left to review."),
    _bp("code_completion", "Complete the code", "code", "code", "code_editor", "direct",
        rules="The stimulus is the starter: the program with a visible blank (___, ..., pass, "
        "or a # TODO line) where the student completes it.",
        checks=(check_code_completion,), options=_PY,
        when="Filling in the missing part of an otherwise complete program.",
        verified="The starter has a blank and differs from the reference; the reference passes "
        "every test."),
    _bp("code_debugging", "Fix the bug", "code", "code", "code_editor", "direct",
        rules="The stimulus is the buggy program with exactly one plausible defect; "
        "reference_solution is the complete corrected program.",
        checks=(check_code_debugging,), options=_PY,
        when="Finding and fixing one defect in a short program.",
        verified="The buggy code parses and fails at least one test; the reference passes all."),
    # --- visual ---
    _bp("diagram_mcq", "Read the diagram (choice)", "visual", "diagram", "multiple_choice",
        "direct", rules=_DIAGRAM_RULE,
        when="A question answered by reading a structure, flow or relationship diagram.",
        verified="The diagram is valid Mermaid; options are distinct with a valid key."),
    _bp("diagram_tf", "Read the diagram (true/false)", "visual", "diagram", "true_false",
        "direct", rules=_DIAGRAM_RULE,
        when="A single claim about a diagram that is definitely true or false.",
        verified="The diagram is valid Mermaid."),
    _bp("diagram_numeric", "Read the diagram (number)", "visual", "diagram", "numeric",
        "direct", rules=_DIAGRAM_RULE + " " + _CALC_RULE,
        when="A count or quantity computed from what a diagram shows.",
        verified="The diagram is valid Mermaid; the key equals its own calculation."),
    _bp("chart_mcq", "Read the chart (choice)", "visual", "chart", "multiple_choice",
        "direct", rules=_CHART_RULE,
        when="Interpreting a trend, comparison or distribution in plotted data.",
        verified="The chart spec is valid; options are distinct with a valid key."),
    _bp("chart_numeric", "Read the chart (number)", "visual", "chart", "numeric", "direct",
        rules=_CHART_RULE + " " + _CALC_RULE,
        when="A value read or computed from plotted data.",
        verified="The chart spec is valid; the key equals its own calculation."),
    _bp("table_mcq", "Read the table (choice)", "visual", "table", "multiple_choice",
        "direct", rules=_TABLE_RULE,
        when="Interpreting rows of structured data, a trace or a lookup table.",
        verified="The table is rectangular; options are distinct with a valid key."),
    _bp("table_numeric", "Read the table (number)", "visual", "table", "numeric", "direct",
        rules=_TABLE_RULE + " " + _CALC_RULE,
        when="A value computed from the cells of a table.",
        verified="The table is rectangular; the key equals its own calculation."),
    # --- programmatic: a seeded program computes every copy ---
    _bp("prog_text_numeric", "Computed numeric", "programmatic", "none", "numeric",
        "programmatic", rules=_PROGRAM_RULE,
        when="Many variants of one calculation with fresh numbers each time.",
        verified="generate(seed) emits K distinct copies, each with a valid numeric key."),
    _bp("prog_text_short", "Computed short answer", "programmatic", "none", "short_text",
        "programmatic", rules=_PROGRAM_RULE,
        when="Many variants of one conversion or trace whose answer is a short token.",
        verified="generate(seed) emits K distinct copies, each with a valid expected answer."),
    _bp("prog_table_numeric", "Computed table (number)", "programmatic", "table", "numeric",
        "programmatic", rules=_PROGRAM_RULE + " " + _TABLE_RULE,
        when="Filling or reading a generated table whose answer is computed.",
        verified="generate(seed) emits K valid tables, each with a computed numeric key."),
    _bp("prog_table_mcq", "Computed table (choice)", "programmatic", "table",
        "multiple_choice", "programmatic", rules=_PROGRAM_RULE + " " + _TABLE_RULE,
        when="Choosing the right reading of a generated table.",
        verified="generate(seed) emits K valid tables, each with a computed choice key."),
    _bp("prog_diagram_mcq", "Computed diagram (choice)", "programmatic", "diagram",
        "multiple_choice", "programmatic", rules=_PROGRAM_RULE + " " + _DIAGRAM_RULE,
        when="Running a procedure on a generated graph or tree and choosing its result.",
        verified="generate(seed) emits K valid diagrams, each with a computed choice key."),
    _bp("prog_diagram_numeric", "Computed diagram (number)", "programmatic", "diagram",
        "numeric", "programmatic", rules=_PROGRAM_RULE + " " + _DIAGRAM_RULE,
        when="Computing a quantity over a generated graph or tree.",
        verified="generate(seed) emits K valid diagrams, each with a computed numeric key."),
    _bp("prog_svg_mcq", "Computed figure (choice)", "programmatic", "svg", "multiple_choice",
        "programmatic", rules=_PROGRAM_RULE + " The figure is drawn as an SVG by the program.",
        when="Reading a generated plot or drawing and choosing its interpretation.",
        verified="generate(seed) emits K stored SVGs, each with a computed choice key."),
    _bp("prog_svg_numeric", "Computed figure (number)", "programmatic", "svg", "numeric",
        "programmatic", rules=_PROGRAM_RULE + " The figure is drawn as an SVG by the program.",
        when="Reading a value off a generated plot or drawing.",
        verified="generate(seed) emits K stored SVGs, each with a computed numeric key."),
)  # fmt: skip

BLUEPRINTS_BY_ID: dict[str, QuestionBlueprint] = {bp.id: bp for bp in BLUEPRINTS}


def get_blueprint(blueprint_id: str) -> QuestionBlueprint:
    """The blueprint named ``blueprint_id``. ``KeyError`` when it is not registered."""
    if blueprint_id not in BLUEPRINTS_BY_ID:
        raise KeyError(f"Blueprint {blueprint_id!r} is not registered.")
    return BLUEPRINTS_BY_ID[blueprint_id]


def offerable_blueprints() -> list[QuestionBlueprint]:
    """Blueprints whose response's grader is built in this install (pint, sympy present) and
    whose stored type is not retired (ADR-087)."""
    from app.assessment.catalog import retired_types
    from graders import available_capabilities

    available = set(available_capabilities())
    retired = retired_types()
    return [
        bp
        for bp in BLUEPRINTS
        if get_response(bp.response).capability in available
        and compat_question_type(bp).value not in retired
    ]


def is_retired(blueprint_id: str) -> bool:
    """Whether a stored blueprint id is out of use (ADR-087): removed from the catalog (as
    ``code_writing`` was), or storing a retired question type."""
    from app.assessment.catalog import retired_types

    blueprint = BLUEPRINTS_BY_ID.get(blueprint_id)
    return blueprint is None or compat_question_type(blueprint).value in retired_types()


def response_options(blueprint: QuestionBlueprint) -> dict[str, Any]:
    """The blueprint's ``options`` plus its stimulus kind, as responses receive them."""
    return {**blueprint.options, "stimulus": blueprint.stimulus}


def carries_stimulus(blueprint: QuestionBlueprint) -> bool:
    """Whether the draft has a ``stimulus`` field: never for ``none``; for ``svg`` only in
    ``programmatic`` mode (a direct LLM call cannot produce a stored SVG file)."""
    if blueprint.stimulus == "none":
        return False
    return not (blueprint.stimulus == "svg" and blueprint.mode == "direct")


#: The legacy ``QuestionType`` a blueprint question is filed under, so coverage cells, the
#: adaptive engine and other rows keyed by type keep working. Grading and validation never
#: read it for a blueprint question: they go through ``blueprint_id``.
_COMPAT_TYPES: dict[str, str] = {
    "multiple_choice": "multiple_choice",
    "multiple_select": "multiple_choice",
    "true_false": "true_false",
    "short_text": "output_prediction",
    "numeric": "numeric_response",
    "equation": "equation_response",
    "ordering": "parsons",
    "code_editor": "coding",
}
#: Code-editor blueprints whose starter is a stimulus keep their own legacy type.
_COMPAT_BY_ID: dict[str, str] = {
    "code_completion": "code_completion",
    "code_debugging": "debugging",
}


def compat_question_type(blueprint: QuestionBlueprint) -> QuestionType:
    """The legacy question type stored beside ``blueprint_id`` (see :data:`_COMPAT_TYPES`)."""
    return QuestionType(_COMPAT_BY_ID.get(blueprint.id, _COMPAT_TYPES[blueprint.response]))


def _model_name(blueprint_id: str) -> str:
    return "".join(part.title() for part in blueprint_id.split("_")) + "Draft"


def compose_draft_model(blueprint: QuestionBlueprint) -> type[TaxonomyClaim]:
    """The structured-output model for one draft (or one programmatic copy) of ``blueprint``:
    ``TaxonomyClaim`` + ``prompt`` + the typed ``stimulus`` + the response fields +
    ``explanation``. Built once per blueprint."""
    return _compose(blueprint.id)


@cache
def _compose(blueprint_id: str) -> type[TaxonomyClaim]:
    blueprint = get_blueprint(blueprint_id)
    response = get_response(blueprint.response)
    options = response_options(blueprint)
    fields: dict[str, Any] = {"prompt": (str, Field(min_length=1))}
    if carries_stimulus(blueprint):
        fields["stimulus"] = (
            STIMULUS_MODELS[blueprint.stimulus],
            Field(description=f"The {blueprint.stimulus} the student reads to answer."),
        )
    fields.update(response.draft_fields(options))
    fields["explanation"] = (str, Field(min_length=1))

    def _response_invariants(self: Any) -> Any:
        problems = response.draft_problems(self, options)
        if problems:
            raise ValueError(" ".join(problems))
        return self

    return create_model(
        _model_name(blueprint_id),
        __base__=TaxonomyClaim,
        __module__=__name__,
        __validators__={
            "_response_invariants": model_validator(mode="after")(_response_invariants)
        },
        **fields,
    )


__all__ = [
    "BLUEPRINTS",
    "BLUEPRINTS_BY_ID",
    "BlueprintGroup",
    "CrossCheck",
    "GenerationMode",
    "QuestionBlueprint",
    "carries_stimulus",
    "check_code_completion",
    "check_code_debugging",
    "check_code_runs",
    "check_code_trace_mcq",
    "check_code_trace_text",
    "check_code_trace_tf",
    "compat_question_type",
    "compose_draft_model",
    "get_blueprint",
    "offerable_blueprints",
    "response_options",
]

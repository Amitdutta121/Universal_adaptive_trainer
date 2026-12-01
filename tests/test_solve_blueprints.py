"""bp2: the blind solver reads blueprint questions (ADR-086) -- stimulus as text, and
multiple choice, multiple select and true/false keys -- with a subject-neutral system prompt.
Solvers are fakes; no model is called."""

from __future__ import annotations

from typing import Any

from app.assessment.catalog import SUBJECTS
from app.domain.questions import Question
from app.generation.solve import SOLVE_SYSTEM, BlindSolver, SolveVerdict, disagrees, student_view

TABLE = {
    "kind": "table",
    "columns": ["Step", "Value"],
    "rows": [["1", "3"], ["2", "5"]],
    "alt": "Two steps and their values.",
    "caption": "Trace",
}


class _Solver:
    def __init__(self, verdict: SolveVerdict) -> None:
        self.verdict = verdict
        self.calls: list[tuple[str, str]] = []

    def complete_structured(self, *, system: str, prompt: str, response_model: Any) -> Any:
        self.calls.append((system, prompt))
        return self.verdict


def _verdict(answer: str, correct: list[str], one: bool = True) -> SolveVerdict:
    return SolveVerdict(answer=answer, correct_options=correct, exactly_one_correct=one)


def test_the_system_prompt_names_no_subject() -> None:
    from test_blueprints import SUBJECT_WORDS

    lowered = SOLVE_SYSTEM.lower()
    banned = {preset.id for preset in SUBJECTS if preset.id != "custom"} | set(SUBJECT_WORDS)
    assert not [word for word in (*banned, "python", "intro") if word.lower() in lowered]


def test_a_multiple_choice_blueprint_shows_its_stimulus_as_text() -> None:
    question = Question(
        prompt="What is the value at step 2?",
        blueprint_id="table_mcq",
        content={"stimulus": TABLE, "options": ["3", "5"], "correct_option_index": 1},
    )
    text, key = student_view(question)  # type: ignore[misc]

    assert key == "B"
    assert text == (
        "What is the value at step 2?\n\n"
        "Table: Trace\nAlt text: Two steps and their values.\n"
        "| Step | Value |\n|---|---|\n| 1 | 3 |\n| 2 | 5 |\n\n"
        "Options:\nA. 3\nB. 5"
    )
    assert "correct_option_index" not in text


def test_a_code_stimulus_is_shown_with_its_language() -> None:
    question = Question(
        prompt="Is the printed value even?",
        blueprint_id="code_trace_tf",
        content={
            "stimulus": {"kind": "code", "language": "python", "source": "print(4 % 2 == 0)\n"},
            "correct_answer": True,
        },
    )
    text, key = student_view(question)  # type: ignore[misc]

    assert key == "A"
    assert "Code (python):\nprint(4 % 2 == 0)" in text
    assert text.endswith("Options:\nA. True\nB. False")


def test_a_multiple_select_key_is_every_correct_letter() -> None:
    question = Question(
        prompt="Which are prime?",
        blueprint_id="text_multi_select",
        content={"options": ["2", "4", "5", "9"], "correct_option_indices": [2, 0]},
    )
    text, key = student_view(question)  # type: ignore[misc]

    assert key == "A,C"
    assert "D. 9\n(Select all that apply.)" in text
    assert "correct_option_indices" not in text


def test_multiple_select_flags_any_set_other_than_the_key() -> None:
    assert not disagrees(_verdict("A, C", ["C", "A"], one=False), "A,C")
    assert disagrees(_verdict("A", ["A"]), "A,C")
    assert disagrees(_verdict("A,C", ["A", "C", "D"], one=False), "A,C")
    # Single-answer rule is unchanged.
    assert not disagrees(_verdict("B", ["B"]), "B")
    assert disagrees(_verdict("B", ["B", "C"], one=False), "B")


def test_the_blind_solver_audits_a_multiple_select_blueprint() -> None:
    agree = _Solver(_verdict("A,C", ["A", "C"], one=False))
    partial = _Solver(_verdict("A", ["A"]))
    question = Question(
        prompt="Which are prime?",
        blueprint_id="text_multi_select",
        content={"options": ["2", "4", "5"], "correct_option_indices": [0, 2]},
    )

    (finding,) = BlindSolver(clients={"x/agree": agree, "y/partial": partial})(question)  # type: ignore[dict-item]

    assert finding.model == "y/partial"
    assert finding.describe("A,C") == "partial answered A (key is A,C)"
    system, _ = agree.calls[0]
    assert system == SOLVE_SYSTEM


def test_blueprints_without_options_and_broken_keys_are_not_solved() -> None:
    numeric = Question(prompt="How many?", blueprint_id="text_numeric", content={"value": 3})
    assert student_view(numeric) is None
    bad_select = Question(
        prompt="Which?",
        blueprint_id="text_multi_select",
        content={"options": ["a", "b"], "correct_option_indices": [5]},
    )
    assert student_view(bad_select) is None
    unknown = Question(prompt="?", blueprint_id="free_form", content={"options": ["a"]})
    assert student_view(unknown) is None

"""bp2: the four-stage blueprint validator (ADR-086).

A question with a ``blueprint_id`` is checked as grounding, stimulus, response + gradable, and
cross-checks; each failure is a deterministic check whose evidence says what to fix, so the
generation retry can repair it. Code runs on the real local executor (no LLM anywhere).
"""

from __future__ import annotations

import importlib.util

import pytest

from app.domain.enums import QuestionType
from app.domain.questions import Question, QuestionCheck
from app.errors import CodeExecutionUnavailableError
from app.validation import DeterministicQuestionValidator
from graders import ExecutorError, set_executor

EXPLANATION = "Worked out step by step."


@pytest.fixture(autouse=True)
def _reset_executor():
    yield
    set_executor(None)


def _code(source: str) -> dict:
    return {"kind": "code", "language": "python", "source": source}


def _question(blueprint_id: str | None, content: dict, **fields) -> Question:
    return Question(id=1, prompt="Answer the question.", blueprint_id=blueprint_id,
                    content=content, **fields)  # fmt: skip


def _checks(question: Question) -> dict[str, QuestionCheck]:
    return {c.name: c for c in DeterministicQuestionValidator().validate(question).checks}


def _failed(checks: dict[str, QuestionCheck]) -> dict[str, QuestionCheck]:
    # Without a session, the grounding checks always fail; they are not under test here.
    grounding = {"approved_taxonomy_ids", "source_chunk_ids"}
    return {name: c for name, c in checks.items() if not c.passed and name not in grounding}


TRACE_MCQ = {
    "stimulus": _code("print(sum(range(4)))"),
    "options": ["6", "10", "4"],
    "correct_option_index": 0,
    "explanation": EXPLANATION,
}


def test_a_valid_blueprint_question_passes_all_four_stages() -> None:
    checks = _checks(_question("code_trace_mcq", TRACE_MCQ))

    assert _failed(checks) == {}
    assert {
        "allowed_blueprint",
        "stimulus_code_valid",
        "mc_no_duplicate_options",
        "explanation_present",
        "gradable",
        "code_trace_key_verified",
        "code_trace_no_distractor_collision",
    } <= set(checks)
    assert "allowed_question_type" not in checks


def test_a_stimulus_error_fails_stage_two_with_the_problem_as_evidence() -> None:
    content = {
        "stimulus": {"kind": "table", "columns": ["n", "f(n)"], "rows": [["1", "1"], ["2"]],
                     "alt": "Values of f."},
        "options": ["1", "2"],
        "correct_option_index": 1,
        "explanation": EXPLANATION,
    }  # fmt: skip
    failed = _failed(_checks(_question("table_mcq", content)))

    assert set(failed) == {"stimulus_table_valid"}
    evidence = failed["stimulus_table_valid"].evidence
    assert "row 1 has 1 cells but the table has 2 columns" in evidence


def test_a_missing_or_unexpected_stimulus_is_a_stage_two_failure() -> None:
    missing = {key: value for key, value in TRACE_MCQ.items() if key != "stimulus"}
    failed = _failed(_checks(_question("code_trace_mcq", missing)))
    assert "a code stimulus is required" in failed["stimulus_code_valid"].evidence

    extra = {"stimulus": _code("x = 1"), "correct_answer": True, "explanation": EXPLANATION}
    failed = _failed(_checks(_question("text_tf", extra)))
    assert "takes no stimulus" in failed["stimulus_none_valid"].evidence


def test_a_response_error_fails_stage_three() -> None:
    content = {"options": ["4", " 4 ", "5"], "correct_option_index": 0, "explanation": " "}
    failed = _failed(_checks(_question("text_mcq", content)))

    assert {"mc_no_duplicate_options", "explanation_present"} <= set(failed)


def test_a_grader_spec_error_fails_gradable_with_the_grader_evidence() -> None:
    content = {
        "reference_solution": "def double(x):\n    return x + 1\n",
        "tests": [{"assert": "assert double(3) == 6"}],
        "explanation": EXPLANATION,
        "stimulus": {"kind": "code", "source": "def double(x):\n    ___\n"},
    }
    failed = _failed(_checks(_question("code_completion", content)))

    assert set(failed) == {"gradable"}
    assert failed["gradable"].evidence

    unmarkable = {**TRACE_MCQ, "correct_option_index": 7}
    failed = _failed(_checks(_question("code_trace_mcq", unmarkable)))
    assert "Cannot be graded" in failed["gradable"].evidence


def test_a_cross_check_error_fails_stage_four_naming_both_answers() -> None:
    content = {"stimulus": _code("print(2 ** 3)"), "expected": "6", "explanation": EXPLANATION}
    failed = _failed(_checks(_question("code_trace_text", content)))

    assert set(failed) == {"code_trace_output_verified"}
    evidence = failed["code_trace_output_verified"].evidence
    assert "'6'" in evidence and "'8" in evidence


def test_a_crashing_stimulus_is_a_hard_failure_not_a_soft_pass() -> None:
    content = {**TRACE_MCQ, "stimulus": _code("print(1 / 0)")}
    failed = _failed(_checks(_question("code_trace_mcq", content)))

    assert "ZeroDivisionError" in failed["code_trace_key_verified"].evidence


def test_an_unregistered_blueprint_fails_grounding_and_stops_there() -> None:
    checks = _checks(_question("free_form", TRACE_MCQ))

    assert set(_failed(checks)) == {"allowed_blueprint"}
    assert "free_form" in checks["allowed_blueprint"].evidence
    assert "gradable" not in checks


def test_an_executor_outage_is_raised_never_recorded_as_a_failed_check() -> None:
    class Down:
        def run(self, request):
            raise ExecutorError("no executor")

    set_executor(Down)
    with pytest.raises(CodeExecutionUnavailableError):
        DeterministicQuestionValidator().validate(_question("code_trace_mcq", TRACE_MCQ))


def test_a_legacy_question_without_a_blueprint_keeps_the_question_type_path() -> None:
    content = {"options": ["a", "b"], "correct_option_index": 0, "explanation": EXPLANATION}
    checks = _checks(_question(None, content, question_type=QuestionType.MULTIPLE_CHOICE))

    assert checks["allowed_question_type"].passed
    assert "allowed_blueprint" not in checks
    assert _failed(checks) == {}


def test_the_soft_pass_answer_check_is_gone() -> None:
    assert importlib.util.find_spec("app.validation.answer_computed") is None
    content = {**TRACE_MCQ, "answer_check": "print(10)"}
    checks = _checks(_question("code_trace_mcq", content))
    assert "answer_computed" not in checks

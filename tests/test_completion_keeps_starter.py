"""A code-completion answer must keep the starter code: only the blanks are the student's.

Without this rule a student could delete the given code and print the expected output, and
pass every output-only question without filling in a blank.
"""

from __future__ import annotations

import pytest

from app.adaptive.scoring import score_answer
from app.domain.enums import Difficulty, QuestionKind, QuestionType
from app.domain.questions import Question
from app.question_types.code_completion import starter_problem

STUB = 'days = 30\nweeks = ____\nleft = ____\nprint(weeks, left)'
REFERENCE = "days = 30\nweeks = days // 7\nleft = days % 7\nprint(weeks, left)"


@pytest.mark.parametrize(
    "answer",
    [
        REFERENCE,
        "days=30\nweeks = days//7\nleft = days % 7  # remainder\nprint(weeks,left)",
        "days = 30\n# work it out\nweeks = days // 7\nleft = days - weeks * 7\nprint(weeks, left)",
    ],
)
def test_an_answer_that_keeps_the_starter_passes(answer: str) -> None:
    assert starter_problem(STUB, answer) is None


@pytest.mark.parametrize(
    "answer",
    [
        "print(4, 2)",  # the given code deleted, the output printed
        "weeks = days // 7\nleft = days % 7\nprint(weeks, left)",  # a given line dropped
        "days = 30\nweeks = days // 7\nleft = days % 7\nprint(4, 2)",  # a given line changed
        "days = 30\nleft = days % 7\nweeks = days // 7\nprint(weeks, left)",  # out of order
    ],
)
def test_an_answer_that_drops_or_changes_the_starter_fails(answer: str) -> None:
    problem = starter_problem(STUB, answer)
    assert problem is not None
    assert "Keep the starter code" in problem


def test_a_line_marked_by_a_todo_comment_may_change() -> None:
    stub = (
        'x = 4\nprint(x * 2)\n# TODO: make the next line a comment\nprint("debug:", x)\n'
        'print("done")'
    )
    assert starter_problem(stub, 'x = 4\nprint(x * 2)\n# print("debug:", x)\nprint("done")') is None
    assert starter_problem(stub, 'print(8)\nprint("done")') is not None


def test_text_inside_a_string_may_change() -> None:
    stub = 'def greet():\n    return "____"'
    assert starter_problem(stub, 'def greet():\n    return "hello"') is None


def test_unreadable_code_is_left_to_the_tests() -> None:
    assert starter_problem(STUB, "print((") is None


def _question(stub: str) -> Question:
    return Question(
        id=1,
        prompt="Fill in the blanks.",
        question_type=QuestionType.CODE_COMPLETION,
        kind=QuestionKind.TESTABLE_PROGRAM,
        difficulty=Difficulty.EASY,
        content={
            "code": stub,
            "reference_solution": REFERENCE,
            "tests": [{"stdin": "", "stdout": "4 2"}],
        },
    )


def test_scoring_rejects_a_hardcoded_answer_before_running_it() -> None:
    scored = score_answer(_question(STUB), "print(4, 2)")
    assert scored.score == 0.0
    assert (scored.passed_tests, scored.total_tests) == (0, 1)
    assert scored.detail is not None
    assert "weeks = ____" in scored.detail or "days = 30" in scored.detail


def test_scoring_still_grades_an_answer_that_keeps_the_starter() -> None:
    assert score_answer(_question(STUB), REFERENCE).score == 100.0

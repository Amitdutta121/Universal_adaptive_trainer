"""Styles whose examples carry their answer key in ``answer_fields`` (numeric, equation, ...).

Before this, ``example_content`` mapped only the choice, Parsons, output and code types, so a
numeric or equation example lost its value, unit and expected answer and every such style failed
its own checks. (Drafting is blueprint-only since ADR-086: ``tests/test_blueprint_styles.py``.)
One course per subject: Intro Python (unchanged), Data Structures and AI in Games
(custom courses that turn numeric answers on), and Physics (a preset that has them by default).
"""

from __future__ import annotations

from typing import Any

import pytest

from app.styles import QuestionStyle
from app.styles.checks import check_example
from app.styles.library import get_library

PYTHON_TYPES = [
    "multiple_choice",
    "true_false",
    "parsons",
    "output_prediction",
    "code_completion",
    "debugging",
    "coding",
]


def _style(prefix: str, question_type: str, examples: list[dict[str, Any]]) -> QuestionStyle:
    return QuestionStyle.model_validate(
        {
            "id": f"{prefix}.computed_answer",
            "subject": prefix,
            "name": "Work out the number",
            "summary": "Compute one quantity from the givens.",
            "question_type": question_type,
            "difficulty_range": ["medium"],
            "checked_by": "Compares the answer with the key",
            "examples": examples,
        }
    )


PHYSICS_NUMERIC = {
    "prompt": (
        "A crate starts from rest at the top of a frictionless ramp 1.00 m high. "
        "Using g = 9.80 m/s^2, how fast is it moving at the bottom?"
    ),
    "answer": "Energy conservation: m*g*h = m*v^2/2, so v = sqrt(2*g*h).",
    "answer_fields": {"value": 4.427, "unit": "m/s", "calculation": "sqrt(2*9.80*1.00)"},
}
PHYSICS_EQUATION = {
    "prompt": (
        "A ball is dropped from rest from height h. Write an expression for its speed just "
        "before it lands, in terms of g and h."
    ),
    "answer": "m*g*h = m*v^2/2 gives v = sqrt(2*g*h).",
    "answer_fields": {"expected": "sqrt(2*g*h)", "variables": ["g", "h"]},
}
DATA_STRUCTURES_NUMERIC = {
    "prompt": "A hash table holds 750 keys in 1000 buckets. What is its load factor?",
    "answer": "Load factor = keys / buckets = 750 / 1000.",
    "answer_fields": {"value": 0.75, "unit": "", "calculation": "750/1000"},
}
AI_GAMES_NUMERIC = {
    "prompt": (
        "In an expectimax tree a chance node leads to a leaf worth 4 with probability 0.3 "
        "and a leaf worth 10 with probability 0.7. What is the chance node's value?"
    ),
    "answer": "Expected value = 0.3*4 + 0.7*10.",
    "answer_fields": {"value": 8.2, "unit": "", "calculation": "0.3*4 + 0.7*10"},
}
AI_GAMES_EQUATION = {
    "prompt": (
        "A move has won w of its n playouts, and its parent has N playouts. With exploration "
        "constant c, write the UCB1 score of the move in terms of w, n, N and c."
    ),
    "answer": "UCB1 adds the exploration bonus c*sqrt(ln(N)/n) to the win rate w/n.",
    "answer_fields": {"expected": "w/n + c*sqrt(ln(N)/n)", "variables": ["w", "n", "N", "c"]},
}


@pytest.mark.parametrize(
    ("prefix", "question_type", "example"),
    [
        pytest.param("physics", "numeric_response", PHYSICS_NUMERIC, id="physics-numeric"),
        pytest.param("physics", "equation_response", PHYSICS_EQUATION, id="physics-equation"),
        pytest.param("c3", "numeric_response", DATA_STRUCTURES_NUMERIC, id="data-structures"),
        pytest.param("c9", "numeric_response", AI_GAMES_NUMERIC, id="ai-games-numeric"),
        pytest.param("c9", "equation_response", AI_GAMES_EQUATION, id="ai-games-equation"),
    ],
)
def test_an_example_with_its_answer_fields_passes_its_type_checks(
    prefix: str, question_type: str, example: dict[str, Any]
) -> None:
    style = _style(prefix, question_type, [example, example])
    assert check_example(style, 0) == []


def test_a_numeric_example_without_answer_fields_says_which_fields_are_missing() -> None:
    bare = {key: value for key, value in PHYSICS_NUMERIC.items() if key != "answer_fields"}
    problems = check_example(_style("physics", "numeric_response", [bare, bare]), 0)
    assert any("answer_fields.value: Field required" in p for p in problems)
    assert any("answer_fields.unit: Field required" in p for p in problems)


def test_a_wrong_numeric_key_fails_the_calculation_check() -> None:
    wrong = {**PHYSICS_NUMERIC, "answer_fields": {**PHYSICS_NUMERIC["answer_fields"], "value": 5.0}}
    problems = check_example(_style("physics", "numeric_response", [wrong, wrong]), 0)
    assert any("fails 'numeric_value_matches_calculation'" in p for p in problems)


def test_an_unknown_answer_field_is_named() -> None:
    extra = {**PHYSICS_NUMERIC, "answer_fields": {**PHYSICS_NUMERIC["answer_fields"], "units": "m"}}
    problems = check_example(_style("physics", "numeric_response", [extra, extra]), 0)
    assert (
        "physics.computed_answer example 1: answer_fields.units is not a numeric_response "
        "field" in problems
    )


def test_python_examples_are_checked_exactly_as_before() -> None:
    for style in get_library("intro_python"):
        assert check_example(style, 0) == [] and check_example(style, 1) == []
    mcq = next(s for s in get_library("intro_python") if s.question_type.value == "multiple_choice")
    stray = mcq.examples[0].model_copy(update={"answer_fields": {"value": 1}})
    problems = check_example(mcq.model_copy(update={"examples": (stray, mcq.examples[1])}), 0)
    assert any("not answer_fields" in p for p in problems)

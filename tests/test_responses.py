"""Responses (ADR-086, bp1): grading plans run through the real graders, response checks and
student views."""

from __future__ import annotations

import pytest

from app.assessment.specs import Unmarkable
from app.responses import RESPONSES, get_response, response_checks
from app.responses.multiple_select import shuffle_options
from graders import get_grader


def grade(kind: str, content: dict, answer: str, options: dict | None = None) -> float:
    plan = get_response(kind).grading_plan(content, None, options or {})
    grader = get_grader(plan.capability)
    assert grader.check_spec(plan.spec) == []
    return grader.grade(plan.spec, plan.rewrite_answer(answer)).score


def failed(checks) -> set[str]:
    return {check.name for check in checks if not check.passed}


def test_all_eight_responses_are_registered() -> None:
    assert sorted(RESPONSES) == [
        "code_editor",
        "equation",
        "multiple_choice",
        "multiple_select",
        "numeric",
        "ordering",
        "short_text",
        "true_false",
    ]


# --- multiple select (acceptance criterion 4) ---------------------------------------------

SELECT = {
    "prompt": "Which are even?",
    "options": ["2", "3", "4", "5"],
    "correct_option_indices": [0, 2],
    "explanation": "2 and 4 divide by 2.",
}


@pytest.mark.parametrize(
    ("answer", "score"),
    [("0,2", 1.0), ("2, 0", 1.0), ("0 2", 1.0), ("0", 0.0), ("0,1,2", 0.0), ("1,3", 0.0)],
)
def test_multiple_select_grades_exactly_the_correct_set(answer: str, score: float) -> None:
    assert grade("multiple_select", SELECT, answer) == score


def test_multiple_select_shuffle_keeps_the_index_mapping() -> None:
    shuffled = shuffle_options(SELECT)
    assert sorted(shuffled["options"]) == sorted(SELECT["options"])
    chosen = {shuffled["options"][i] for i in shuffled["correct_option_indices"]}
    assert chosen == {"2", "4"}
    assert shuffle_options(SELECT) == shuffled  # deterministic
    answer = ",".join(str(i) for i in shuffled["correct_option_indices"])
    assert grade("multiple_select", shuffled, answer) == 1.0


def test_multiple_select_checks_catch_all_correct_and_duplicates() -> None:
    options = {"stimulus": "none"}
    assert failed(response_checks("multiple_select", SELECT, options)) == set()
    every = {**SELECT, "correct_option_indices": [0, 1, 2, 3]}
    assert "ms_has_a_wrong_option" in failed(response_checks("multiple_select", every, options))
    dupes = {**SELECT, "options": ["2", "3", " 2", "5"]}
    assert "ms_no_duplicate_options" in failed(response_checks("multiple_select", dupes, options))
    with pytest.raises(Unmarkable):
        get_response("multiple_select").grading_plan(
            {**SELECT, "correct_option_indices": []}, None, {}
        )


# --- ordering (acceptance criterion 4) ----------------------------------------------------

STEPS = {
    "prompt": "Order the steps.",
    "blocks": [
        {"id": "s1", "text": "Open"},
        {"id": "s2", "text": "Send"},
        {"id": "s3", "text": "Close"},
    ],
    "correct_order": ["s1", "s2", "s3"],
    "explanation": "Open, then send, then close.",
}
FLAT = {"allow_indent": False}


@pytest.mark.parametrize(
    ("answer", "score"),
    [
        ("s1,s2,s3", 1.0),
        ("s1\ns2\ns3", 1.0),
        ("s1\n    s2\ns3", 1.0),  # indents are ignored when the blueprint has none
        ("s2,s1,s3", 0.0),
        ("s1,s2", 0.0),
    ],
)
def test_indent_zero_ordering_grades_through_structured_ordering(answer: str, score: float) -> None:
    assert grade("ordering", STEPS, answer, FLAT) == score


def test_indented_ordering_checks_indents_and_compiles() -> None:
    code = {
        "prompt": "Arrange the function.",
        "blocks": [
            {"id": "a", "text": "def f(x):", "indent": 0},
            {"id": "b", "text": "return x + 1", "indent": 1},
        ],
        "correct_order": ["a", "b"],
        "explanation": "The body is indented.",
    }
    options = {"allow_indent": True, "code_language": "python"}
    assert grade("ordering", code, "a\n    b", options) == 1.0
    assert grade("ordering", code, "a\nb", options) == 0.0
    assert failed(response_checks("ordering", code, options)) == set()
    broken = {**code, "blocks": [code["blocks"][0], {**code["blocks"][1], "indent": 0}]}
    assert "ordering_reference_compiles" in failed(response_checks("ordering", broken, options))
    # The compile check is only for code puzzles.
    names = {check.name for check in response_checks("ordering", STEPS, FLAT)}
    assert "ordering_reference_compiles" not in names


def test_ordering_checks_catch_an_unused_block_and_views_hide_order_and_indent() -> None:
    unused = {**STEPS, "correct_order": ["s1", "s2"]}
    assert "ordering_uses_every_block_once" in failed(response_checks("ordering", unused, FLAT))
    indented = {"allow_indent": True}
    content = {**STEPS, "blocks": [{**block, "indent": 2} for block in STEPS["blocks"]]}
    view = get_response("ordering").student_view(content, seed=3, options=indented)
    assert {block["indent"] for block in view.blocks} == {0}
    assert sorted(block["id"] for block in view.blocks) == ["s1", "s2", "s3"]
    again = get_response("ordering").student_view(content, seed=3, options=indented)
    assert again.blocks == view.blocks


# --- the other responses ------------------------------------------------------------------


def test_multiple_choice_and_true_false_grade() -> None:
    mc = {"options": ["1", "2"], "correct_option_index": 1, "explanation": "x"}
    assert grade("multiple_choice", mc, "1") == 1.0
    assert grade("multiple_choice", mc, "0") == 0.0
    tf = {"correct_answer": False, "explanation": "x"}
    assert grade("true_false", tf, "False") == 1.0
    assert grade("true_false", tf, " false ") == 1.0
    assert grade("true_false", tf, "True") == 0.0


@pytest.mark.parametrize(
    ("normalizer", "expected", "answer", "score"),
    [
        ("exact", "Hello", "Hello\n", 1.0),
        ("exact", "Hello", "hello", 0.0),
        ("whitespace_folded", "a  b", " a b ", 1.0),
        ("case_insensitive", "Hello", "HELLO", 1.0),
        ("token_sequence", "1 2 3", "1, 2,3", 1.0),
        ("token_sequence", "1 2 3", "1 3 2", 0.0),
        ("binary_hex", "0x1F", "1f", 1.0),
        ("binary_hex", "0b1010_0001", "1010 0001", 1.0),
        ("binary_hex", "0b0101", "101", 0.0),
    ],
)
def test_short_text_normalizers(normalizer: str, expected: str, answer: str, score: float) -> None:
    content = {"expected": expected, "normalizer": normalizer, "explanation": "x"}
    assert grade("short_text", content, answer) == score


def test_short_text_takes_its_normalizer_from_the_blueprint_when_not_stored() -> None:
    content = {"expected": "Yes", "explanation": "x"}
    assert grade("short_text", content, "yes", {"normalizer": "case_insensitive"}) == 1.0
    assert grade("short_text", content, "yes", {}) == 0.0
    bad = {"expected": "x", "normalizer": "fuzzy", "explanation": "x"}
    assert "short_text_normalizer_known" in failed(response_checks("short_text", bad, {}))


def test_numeric_grades_and_checks_its_calculation() -> None:
    content = {
        "prompt": "A buffer holds 4 blocks of 256 bytes. How many bytes?",
        "value": 1024,
        "unit": "",
        "relative_tolerance": 0,
        "absolute_tolerance": 0.001,
        "calculation": "4*256",
        "explanation": "4 * 256 = 1024.",
    }
    assert grade("numeric", content, "1024") == 1.0
    assert grade("numeric", content, "1000") == 0.0
    assert failed(response_checks("numeric", content, {})) == set()
    wrong = {**content, "value": 1000}
    assert "numeric_value_matches_calculation" in failed(response_checks("numeric", wrong, {}))
    leaked = {**content, "prompt": content["prompt"] + " (It is 1024.)"}
    assert "numeric_value_not_in_prompt" in failed(response_checks("numeric", leaked, {}))
    missing = {**content, "calculation": None}
    assert "numeric_value_matches_calculation" in failed(response_checks("numeric", missing, {}))


def test_equation_grades_by_equivalence() -> None:
    content = {"expected": "n*(n-1)/2", "variables": ["n"], "explanation": "x"}
    assert grade("equation", content, "(n^2 - n)/2") == 1.0
    assert grade("equation", content, "count = n*(n-1)/2") == 1.0
    assert grade("equation", content, "n^2/2") == 0.0


def test_code_editor_grades_by_tests_and_starts_from_the_stimulus() -> None:
    content = {
        "prompt": "Write add(a, b).",
        "stimulus": {"kind": "code", "source": "def add(a, b):\n    ___\n"},
        "reference_solution": "def add(a, b):\n    return a + b\n",
        "tests": [{"assert": "assert add(2, 3) == 5"}, {"assert": "assert add(-1, 1) == 0"}],
        "explanation": "Return the sum.",
    }
    assert grade("code_editor", content, content["reference_solution"]) == 1.0
    assert grade("code_editor", content, "def add(a, b):\n    return a - b\n") < 1.0
    view = get_response("code_editor").student_view(content, seed=0, options={"stimulus": "code"})
    assert view.starter_code == content["stimulus"]["source"]
    writing = get_response("code_editor").student_view(
        {**content, "starter_code": "# start"}, seed=0, options={"stimulus": "none"}
    )
    assert writing.starter_code == "# start"
    assert failed(response_checks("code_editor", content, {"stimulus": "code"})) == set()
    broken = {**content, "reference_solution": "def add(:"}
    assert "code_reference_parses" in failed(response_checks("code_editor", broken, {}))


ANSWER_KEYS = {
    "correct_option_index",
    "correct_option_indices",
    "correct_answer",
    "expected",
    "value",
    "calculation",
    "correct_order",
    "reference_solution",
    "tests",
}


def test_no_student_view_carries_an_answer_key() -> None:
    content = {
        "options": ["a", "b"],
        "correct_option_index": 0,
        "correct_option_indices": [0],
        "correct_answer": True,
        "expected": "SECRET",
        "value": 42.0,
        "unit": "ms",
        "calculation": "6*7",
        "blocks": [{"id": "x", "text": "t"}],
        "correct_order": ["x"],
        "reference_solution": "SECRET",
        "tests": [{"assert": "SECRET"}],
        "variables": ["n"],
    }
    for kind, response in RESPONSES.items():
        view = response.student_view(content, seed=1, options={"stimulus": "none"})
        published = {k: v for k, v in vars(view).items() if v is not None}
        assert not (set(published) & ANSWER_KEYS), kind
        assert "SECRET" not in repr(published), kind
        assert "42" not in repr(published.get("answer_hint")), kind


def test_multiple_select_shuffle_never_drops_an_out_of_range_key() -> None:
    for bad in ([0, 7], [-1, 2]):
        content = {**SELECT, "correct_option_indices": bad}
        assert shuffle_options(content) == content


def test_code_writing_starter_must_not_be_the_reference() -> None:
    content = {
        "prompt": "Write add(a, b).",
        "reference_solution": "def add(a, b):\n    return a + b\n",
        "tests": [{"assert": "assert add(2, 3) == 5"}],
        "explanation": "Return the sum.",
    }
    writing = {"stimulus": "none"}
    starter = {**content, "starter_code": "def add(a, b):\n    pass\n"}
    assert failed(response_checks("code_editor", starter, writing)) == set()
    leak = {**content, "starter_code": "def add(a, b):\n    # sum\n    return a + b\n"}
    assert failed(response_checks("code_editor", leak, writing)) == {"code_starter_not_reference"}

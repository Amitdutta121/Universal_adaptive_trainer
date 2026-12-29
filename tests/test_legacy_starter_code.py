"""Legacy (no-blueprint) code questions start the editor from their code, as blueprints do."""

from __future__ import annotations

import pytest

from app.assessment.serving import student_payload
from app.domain.enums import QuestionType

STUB = "price = 5\nqty = 2\n____"


@pytest.mark.parametrize("question_type", [QuestionType.CODE_COMPLETION, QuestionType.DEBUGGING])
def test_editor_types_serve_their_code_as_starter_code(question_type: QuestionType) -> None:
    payload = student_payload(
        blueprint_id=None,
        question_type=question_type,
        content={"prompt": "p", "code": STUB, "reference_solution": "x", "tests": []},
        seed=1,
    )
    assert payload.starter_code == STUB
    assert payload.code is None  # not also shown read-only beside the editor
    assert payload.code_language == "python"


def test_output_prediction_still_shows_its_code_to_read() -> None:
    payload = student_payload(
        blueprint_id=None,
        question_type=QuestionType.OUTPUT_PREDICTION,
        content={"prompt": "p", "code": "print(1)", "expected_output": "1"},
        seed=1,
    )
    assert payload.code == "print(1)"
    assert payload.starter_code is None

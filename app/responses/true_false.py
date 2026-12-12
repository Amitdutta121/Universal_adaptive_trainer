"""True / false: graded by ``structured.choice`` over the options ``true`` and ``false``.

Answered by text (``answer_by="text"``): the grader strips and case-folds, so ``"True"``,
``"true "`` and ``"TRUE"`` all choose the first option.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.assessment.specs import GradingPlan, Unmarkable
from app.domain.questions import QuestionCheck
from app.responses.base import DraftFields, ResponseView, explanation, same


class TrueFalse:
    kind = "true_false"
    capability = "structured.choice"

    def draft_fields(self, options: Mapping[str, Any]) -> DraftFields:
        del options
        return {"correct_answer": (bool, ...)}

    def draft_problems(self, draft: Any, options: Mapping[str, Any]) -> list[str]:
        del draft, options
        return []

    def reference_answer(self, content: dict) -> str | None:
        answer = content.get("correct_answer")
        return ("true" if answer else "false") if isinstance(answer, bool) else None

    def grading_plan(
        self, content: dict, tests: object, options: Mapping[str, Any]
    ) -> GradingPlan:
        del tests, options
        expected = content.get("correct_answer")
        if not isinstance(expected, bool):
            raise Unmarkable("no correct answer is recorded")
        return GradingPlan(
            self.capability,
            {
                "options": ["true", "false"],
                "correct": [0 if expected else 1],
                "answer_by": "text",
                "explanation": explanation(content),
            },
            same,
        )

    def authoring_checks(self, content: dict, options: Mapping[str, Any]) -> list[QuestionCheck]:
        """A boolean ``correct_answer`` is ``gradable``'s (the grading plan requires one)."""
        del content, options
        return []

    def student_view(
        self, content: dict, *, seed: int, options: Mapping[str, Any]
    ) -> ResponseView:
        del content, seed, options
        return ResponseView(options=["True", "False"])


RESPONSE = TrueFalse()

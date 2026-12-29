"""Multiple choice: pick one option; graded by ``structured.choice`` (single index)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pydantic import Field

from app.assessment.specs import GradingPlan, Unmarkable
from app.domain.questions import QuestionCheck
from app.responses.base import DraftFields, ResponseView, explanation, make_check, same


def _texts(content: dict) -> list[str] | None:
    options = content.get("options")
    return [str(option) for option in options] if isinstance(options, list) else None


def no_duplicate_options(content: dict, name: str) -> QuestionCheck:
    """Duplicates still grade (by index), but leave the student two identical choices."""
    texts = _texts(content) or []
    folded = [" ".join(text.split()).casefold() for text in texts]
    return make_check(
        name, bool(texts) and len(set(folded)) == len(folded), "No duplicate options"
    )


class MultipleChoice:
    kind = "multiple_choice"
    capability = "structured.choice"

    def draft_fields(self, options: Mapping[str, Any]) -> DraftFields:
        del options
        return {
            "options": (list[str], Field(min_length=2)),
            "correct_option_index": (
                int,
                Field(ge=0, description="Zero-based index of the one correct option."),
            ),
        }

    def draft_problems(self, draft: Any, options: Mapping[str, Any]) -> list[str]:
        del options
        if draft.correct_option_index >= len(draft.options):
            return ["correct_option_index must refer to an option."]
        return []

    def reference_answer(self, content: dict) -> str | None:
        texts = _texts(content)
        index = content.get("correct_option_index")
        if texts is None or not isinstance(index, int) or not 0 <= index < len(texts):
            return None
        return texts[index]

    def grading_plan(
        self, content: dict, tests: object, options: Mapping[str, Any]
    ) -> GradingPlan:
        del tests, options
        index = content.get("correct_option_index")
        texts = _texts(content)
        if not isinstance(index, int) or isinstance(index, bool):
            raise Unmarkable("no correct option is recorded")
        if texts is None or not 0 <= index < len(texts):
            raise Unmarkable("the correct option is not among the options")
        return GradingPlan(
            self.capability,
            {"options": texts, "correct": [index], "explanation": explanation(content)},
            same,
        )

    def authoring_checks(self, content: dict, options: Mapping[str, Any]) -> list[QuestionCheck]:
        """Option count, blank options and the correct index are ``gradable``'s (check_spec)."""
        del options
        return [no_duplicate_options(content, "mc_no_duplicate_options")]

    def student_view(
        self, content: dict, *, seed: int, options: Mapping[str, Any]
    ) -> ResponseView:
        del seed, options
        return ResponseView(options=_texts(content))


RESPONSE = MultipleChoice()

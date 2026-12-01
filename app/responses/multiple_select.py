"""Multiple select: tick every correct option; graded by ``structured.choice``.

The answer convention is the grader's: the chosen option indices, separated by commas and/or
whitespace (``"0,2"``); full marks only for exactly the correct set.
"""

from __future__ import annotations

import hashlib
import random
from collections.abc import Mapping
from typing import Any

from pydantic import Field

from app.assessment.specs import GradingPlan, Unmarkable
from app.domain.questions import QuestionCheck
from app.responses.base import DraftFields, ResponseView, explanation, make_check, same, shuffle_key
from app.responses.multiple_choice import no_duplicate_options


def _indices(value: object) -> list[int] | None:
    if not isinstance(value, list) or not all(
        isinstance(item, int) and not isinstance(item, bool) for item in value
    ):
        return None
    return value


def option_order(prompt: str, count: int) -> list[int]:
    """Position ``i`` of the shuffled options holds old option ``order[i]``; seeded by the
    prompt, so the same draft always shuffles the same way."""
    order = list(range(count))
    seed = int(hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16], 16)
    random.Random(seed).shuffle(order)
    return order


def shuffle_options(content: dict) -> dict:
    """``content`` with its options in a prompt-seeded order, correct indices following.

    Models put correct answers first far more often than chance; this keeps the index mapping
    exact, so the shuffled question grades the same answers (by text) as the original.
    """
    options = content.get("options")
    correct = _indices(content.get("correct_option_indices"))
    if (
        not isinstance(options, list)
        or correct is None
        or any(not 0 <= old < len(options) for old in correct)
    ):
        # Nothing to shuffle safely: an out-of-range key is left for the checks to reject
        # rather than silently dropped (which would change the answer key).
        return dict(content)
    order = option_order(shuffle_key(content), len(options))
    return {
        **content,
        "options": [options[old] for old in order],
        "correct_option_indices": sorted(order.index(old) for old in correct),
    }


class MultipleSelect:
    kind = "multiple_select"
    capability = "structured.choice"

    def draft_fields(self, options: Mapping[str, Any]) -> DraftFields:
        del options
        return {
            "options": (list[str], Field(min_length=2)),
            "correct_option_indices": (
                list[int],
                Field(
                    min_length=1,
                    description="Zero-based indices of every correct option, each listed once.",
                ),
            ),
        }

    def draft_problems(self, draft: Any, options: Mapping[str, Any]) -> list[str]:
        del options
        indices = draft.correct_option_indices
        problems = []
        if len(set(indices)) != len(indices):
            problems.append("correct_option_indices must not list an index twice.")
        if any(not 0 <= index < len(draft.options) for index in indices):
            problems.append("every correct_option_indices entry must refer to an option.")
        return problems

    def reference_answer(self, content: dict) -> str | None:
        options = content.get("options")
        indices = _indices(content.get("correct_option_indices"))
        if not isinstance(options, list) or not indices:
            return None
        if any(not 0 <= index < len(options) for index in indices):
            return None
        return "; ".join(str(options[index]) for index in sorted(indices))

    def grading_plan(
        self, content: dict, tests: object, options: Mapping[str, Any]
    ) -> GradingPlan:
        del tests, options
        texts = content.get("options")
        indices = _indices(content.get("correct_option_indices"))
        if not indices:
            raise Unmarkable("no correct options are recorded")
        if not isinstance(texts, list):
            raise Unmarkable("no options are recorded")
        return GradingPlan(
            self.capability,
            {
                "options": [str(option) for option in texts],
                "correct": sorted(indices),
                "explanation": explanation(content),
            },
            same,
        )

    def authoring_checks(self, content: dict, options: Mapping[str, Any]) -> list[QuestionCheck]:
        """Range and duplicates of the correct indices are ``gradable``'s (check_spec)."""
        del options
        texts = content.get("options")
        indices = _indices(content.get("correct_option_indices")) or []
        some_wrong = isinstance(texts, list) and len(set(indices)) < len(texts)
        return [
            no_duplicate_options(content, "ms_no_duplicate_options"),
            make_check(
                "ms_has_a_wrong_option",
                some_wrong,
                "At least one option is wrong",
                None if some_wrong else "Every option is marked correct.",
            ),
        ]

    def student_view(
        self, content: dict, *, seed: int, options: Mapping[str, Any]
    ) -> ResponseView:
        del seed, options
        texts = content.get("options")
        return ResponseView(
            options=[str(option) for option in texts] if isinstance(texts, list) else None,
            select_many=True,
            answer_hint="Select every correct option.",
        )


RESPONSE = MultipleSelect()

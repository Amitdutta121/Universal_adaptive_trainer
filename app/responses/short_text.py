"""Short text: the student types a short answer; graded by ``text.normalized_match``.

``normalizer`` names how strictly the answer must match ``expected``. Two modes are the
grader's own flags; the other two rewrite both sides before the grader compares them, so
``graders/text.py`` stays unchanged:

- ``exact``: line endings and one trailing newline only (a program's output).
- ``whitespace_folded``: every run of whitespace is one space; ends trimmed.
- ``case_insensitive``: case is folded.
- ``token_sequence``: whitespace- or comma-separated tokens, compared as a sequence
  (``"1, 2,3"`` matches ``"1 2 3"``).
- ``binary_hex``: a binary or hex literal; spaces and underscores are ignored, a leading
  ``0b``/``0x``/``0o`` prefix is dropped and case is folded. Leading zeros still count,
  because a bit width can be part of the answer.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from typing import Any, Literal, get_args

from pydantic import Field

from app.assessment.specs import GradingPlan, Unmarkable
from app.domain.questions import QuestionCheck
from app.responses.base import DraftFields, ResponseView, explanation, make_check, same

Normalizer = Literal[
    "exact", "whitespace_folded", "case_insensitive", "token_sequence", "binary_hex"
]
NORMALIZERS: tuple[str, ...] = get_args(Normalizer)

_TOKEN_SEPARATORS = re.compile(r"[,\s]+")
_RADIX_PREFIX = re.compile(r"^0[bxo]", re.IGNORECASE)


def _tokens(text: str) -> str:
    return " ".join(token for token in _TOKEN_SEPARATORS.split(text.strip()) if token)


def _binary_hex(text: str) -> str:
    compact = "".join(text.split()).replace("_", "").casefold()
    return _RADIX_PREFIX.sub("", compact)


#: Rewrites applied to both the answer and ``expected`` before the grader compares them.
_REWRITES: dict[str, Callable[[str], str]] = {"token_sequence": _tokens, "binary_hex": _binary_hex}
#: The grader's own flags, per mode.
_FLAGS: dict[str, dict[str, bool]] = {
    "exact": {},
    "whitespace_folded": {"collapse_whitespace": True},
    "case_insensitive": {"fold_case": True},
    "token_sequence": {"collapse_whitespace": True},
    "binary_hex": {},
}

_HINTS = {
    "exact": "Type the answer exactly.",
    "whitespace_folded": "Type the answer; extra spaces are ignored.",
    "case_insensitive": "Type the answer; capitals do not matter.",
    "token_sequence": "Type the items in order, separated by spaces or commas.",
    "binary_hex": "Type the value; spaces, underscores and a 0b/0x prefix are ignored.",
}


def normalizer_of(content: dict, options: Mapping[str, Any]) -> str:
    stored = content.get("normalizer")
    if isinstance(stored, str):
        return stored
    return str(options.get("normalizer", "exact"))


class ShortText:
    kind = "short_text"
    capability = "text.normalized_match"

    def draft_fields(self, options: Mapping[str, Any]) -> DraftFields:
        default = options.get("normalizer", "exact")
        return {
            "expected": (str, Field(min_length=1, description="The one correct answer text.")),
            "normalizer": (
                Normalizer,
                Field(
                    default=default,
                    description="How strictly an answer must match expected.",
                ),
            ),
        }

    def draft_problems(self, draft: Any, options: Mapping[str, Any]) -> list[str]:
        del options
        rewrite = _REWRITES.get(draft.normalizer)
        if rewrite is not None and not rewrite(draft.expected):
            return [f"expected is empty once normalized ({draft.normalizer})."]
        if not draft.expected.strip():
            return ["expected must not be blank."]
        return []

    def reference_answer(self, content: dict) -> str | None:
        expected = content.get("expected")
        return expected if isinstance(expected, str) else None

    def grading_plan(
        self, content: dict, tests: object, options: Mapping[str, Any]
    ) -> GradingPlan:
        del tests
        expected = content.get("expected")
        if not isinstance(expected, str) or not expected.strip():
            raise Unmarkable("no expected answer is recorded")
        mode = normalizer_of(content, options)
        if mode not in NORMALIZERS:
            raise Unmarkable(f"unknown normalizer {mode!r}")
        rewrite = _REWRITES.get(mode, same)
        spec: dict[str, Any] = {
            "expected": rewrite(expected),
            **_FLAGS[mode],
            "explanation": explanation(content),
        }
        return GradingPlan(self.capability, spec, rewrite)

    def authoring_checks(self, content: dict, options: Mapping[str, Any]) -> list[QuestionCheck]:
        expected = content.get("expected")
        mode = normalizer_of(content, options)
        known = mode in NORMALIZERS
        usable = (
            known
            and isinstance(expected, str)
            and bool(_REWRITES.get(mode, str.strip)(expected).strip())
        )
        return [
            make_check(
                "short_text_normalizer_known",
                known,
                "The answer's normalizer is known",
                None if known else f"{mode!r} is not one of {', '.join(NORMALIZERS)}.",
            ),
            make_check("short_text_expected_present", usable, "Expected answer is not empty"),
        ]

    def student_view(
        self, content: dict, *, seed: int, options: Mapping[str, Any]
    ) -> ResponseView:
        del seed
        return ResponseView(answer_hint=_HINTS.get(normalizer_of(content, options)))


RESPONSE = ShortText()

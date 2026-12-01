"""Responses: how a student answers and how that answer is graded (ADR-086).

One module per :data:`~app.responses.base.ResponseKind`, each exposing ``RESPONSE``. Subject-
neutral by rule (``tests/test_responses.py`` scans this package). See
:mod:`app.responses.base` for the seam and the allowed dependencies.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.domain.questions import QuestionCheck
from app.responses import (
    code_editor,
    equation,
    multiple_choice,
    multiple_select,
    numeric,
    ordering,
    short_text,
    true_false,
)
from app.responses.base import ResponseKind, ResponseModule, ResponseView, explanation_check

RESPONSES: dict[str, ResponseModule] = {
    module.RESPONSE.kind: module.RESPONSE
    for module in (
        multiple_choice,
        multiple_select,
        true_false,
        short_text,
        numeric,
        equation,
        ordering,
        code_editor,
    )
}


def get_response(kind: str) -> ResponseModule:
    """The module for ``kind``. ``KeyError`` when there is none."""
    if kind not in RESPONSES:
        raise KeyError(f"Response kind {kind!r} is not built.")
    return RESPONSES[kind]


def response_checks(kind: str, content: dict, options: Mapping[str, Any]) -> list[QuestionCheck]:
    """Stage-3 response-only checks for ``content``, plus "an explanation exists"."""
    return [*get_response(kind).authoring_checks(content, options), explanation_check(content)]


__all__ = [
    "RESPONSES",
    "ResponseKind",
    "ResponseModule",
    "ResponseView",
    "get_response",
    "response_checks",
]

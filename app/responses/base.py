"""The response seam (ADR-086): how a student answers and how that answer is graded.

A response is one module under :mod:`app.responses` exposing ``RESPONSE``, an object
implementing :class:`ResponseModule`. Everything that differs between ways of answering lives
there -- the draft fields the generator must return, the model-level invariants of those fields,
what a reviewer sees as "the answer", the grader capability and spec, the response-only
authoring checks and what a student may see -- so a blueprint composes a stimulus with one
response and nothing else branches on the response kind.

``options`` is the blueprint's ``options`` mapping plus ``"stimulus"``: the blueprint's stimulus
kind, for the one response (``code_editor``) whose fields depend on it.

Allowed dependencies: ``app.domain``, ``app.assessment.specs``, ``app.config`` (run limits),
``app.stimuli``, ``pydantic`` and ``graders``; never ``app.generation``, ``app.adaptive``,
``app.persistence`` or ``app.web``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, Protocol, runtime_checkable

from app.assessment.specs import GradingPlan
from app.domain.questions import QuestionCheck

ResponseKind = Literal[
    "multiple_choice",
    "multiple_select",
    "true_false",
    "short_text",
    "numeric",
    "equation",
    "ordering",
    "code_editor",
]

#: ``name -> (annotation, FieldInfo)``, as :func:`pydantic.create_model` takes them.
DraftFields = dict[str, tuple[Any, Any]]


@dataclass(frozen=True)
class ResponseView:
    """What a student may see of a response besides the prompt and stimulus.

    A whitelist: anything not named here is never published, because ``content`` holds the
    answer. ``blocks`` items are ``{"id", "text", "indent"}``.
    """

    options: list[str] | None = None
    #: Multiple select: the student may choose several options.
    select_many: bool = False
    blocks: list[dict[str, Any]] | None = None
    #: Ordering: whether the student sets an indent for each block.
    allow_indent: bool | None = None
    #: A short instruction on the answer's form, e.g. "Give a number with its unit (m/s)."
    answer_hint: str | None = None
    #: Numeric only: whether the answer takes a unit.
    takes_unit: bool | None = None
    #: Code editor only: what the editor starts with, and its language.
    starter_code: str | None = None
    code_language: str | None = None


@runtime_checkable
class ResponseModule(Protocol):
    kind: ResponseKind
    #: The grader capability that scores this response (``graders`` registry name).
    capability: str

    def draft_fields(self, options: Mapping[str, Any]) -> DraftFields:
        """The fields this response adds to a composed draft model."""
        ...

    def draft_problems(self, draft: Any, options: Mapping[str, Any]) -> list[str]:
        """Model-level invariants of a parsed draft (field-level ones are in the fields)."""
        ...

    def reference_answer(self, content: dict) -> str | None:
        """What a reviewer sees as "the answer": the right option's text, the number, ..."""
        ...

    def grading_plan(
        self, content: dict, tests: object, options: Mapping[str, Any]
    ) -> GradingPlan:
        """Capability, grader spec and answer rewrite. Raises ``Unmarkable``."""
        ...

    def authoring_checks(self, content: dict, options: Mapping[str, Any]) -> list[QuestionCheck]:
        """Deterministic response-only checks for a newly generated question (no code runs)."""
        ...

    def student_view(
        self, content: dict, *, seed: int, options: Mapping[str, Any]
    ) -> ResponseView: ...


# --- helpers ---------------------------------------------------------------------------------


def make_check(
    name: str, passed: bool, detail: str, evidence: str | None = None
) -> QuestionCheck:
    """A deterministic error-severity check (``app.validation.report.make_check``'s shape,
    built here so this leaf package does not import the validation service)."""
    return QuestionCheck(name=name, passed=passed, detail=detail, evidence=evidence)


def explanation(content: dict) -> str | None:
    text = content.get("explanation")
    return text if isinstance(text, str) and text.strip() else None


def same(answer: str) -> str:
    return answer


def present_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def number(value: object) -> float | None:
    """A finite real number from stored content, or ``None`` (``bool`` is not a number)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    result = float(value)
    return result if math.isfinite(result) else None


def string_list(value: object) -> list[str] | None:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        return None
    return value


def explanation_check(content: dict) -> QuestionCheck:
    return make_check(
        "explanation_present", present_text(content.get("explanation")), "Explanation exists"
    )


def shuffle_key(content: dict[str, Any]) -> str:
    """What seeds a content dict's option shuffle: its prompt, plus its stimulus when it has
    one. Programmatic copies share a prompt and their program prints the answer in a fixed
    place, so seeding by the prompt alone would put the answer at one position in every copy."""
    import json

    prompt = str(content.get("prompt", ""))
    stimulus = content.get("stimulus")
    if not stimulus:
        return prompt
    return prompt + "|" + json.dumps(stimulus, sort_keys=True, default=str)

"""Quiz questions of every blueprint and type, through the same seams as the bank (ADR-086).

A quiz question is stored like a bank question: a validated draft of its blueprint (or legacy
type) in ``content``, the prompt and test columns, and the static ``explanation``.

- A **blueprint** question is validated against the blueprint's composed draft model and the
  validator's deterministic stages 2-4 (stimulus, response + gradable, cross-checks; stage 1's
  grounding is the quiz's own syllabus check). Only ``direct`` blueprints: a ``programmatic``
  blueprint's guarantee is that a program computed the key, which a written question cannot
  keep.
- A **legacy** question keeps its type module's schema and authoring checks.

What a student may see is the shared whitelist (:func:`app.assessment.serving.student_payload`)
and marking is the shared scorer (``plan_for_blueprint`` for a blueprint question), so a quiz
question is checked, shown and graded exactly as the adaptive classroom does the same
blueprint. Only the choice of question differs: a quiz serves the same fixed questions to
everyone.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from app.adaptive.scoring import score_answer
from app.assessment.blueprints import BLUEPRINTS_BY_ID, compat_question_type, compose_draft_model
from app.assessment.serving import student_payload
from app.domain.enums import QuestionType
from app.domain.mastery import MAX_SCORE
from app.domain.questions import Question
from app.errors import CodeExecutionUnavailableError, DomainRuleError
from app.generation.schemas import (
    MultipleChoiceDraft,
    blueprint_columns,
    blueprint_content,
    build_content,
    prompt_fields_from_draft,
    shuffle_options,
)
from app.persistence.models import QuizQuestionRow
from app.question_types import get_type
from app.validation.blueprint_checks import content_checks
from app.validation.runner import LocalCodeRunner

from .schemas import QuizAnswerOut, QuizQuestionIn, StudentQuizQuestionOut, tidy_fences

logger = logging.getLogger(__name__)

#: Fields of a draft that are not the question: the taxonomy claim the quiz gives itself.
_CLAIM_FIELDS = frozenset({"topic_id", "subtopic_ids"})


@dataclass(frozen=True)
class PreparedQuestion:
    """A validated, checked question ready to store."""

    subtopic_id: int
    question_type: QuestionType
    prompt: str
    content: dict[str, Any]
    tests: str | None
    explanation: str
    blueprint_id: str | None = None
    difficulty: str | None = None


def _first_error(exc: ValidationError) -> str:
    first = exc.errors()[0]
    where = ".".join(str(part) for part in first["loc"] if part not in _CLAIM_FIELDS)
    return f"{where}: {first['msg']}" if where else first["msg"]


def _failed_checks(label: str, failed: list) -> DomainRuleError:
    return DomainRuleError(
        f"{label} failed its checks.",
        # Evidence says why a check failed; detail is often only what the check looks at.
        detail="; ".join(f"{c.name}: {c.evidence or c.detail or 'failed'}" for c in failed),
    )


def _tidy(content: dict[str, Any]) -> dict[str, Any]:
    fields = {k: v for k, v in content.items() if k not in _CLAIM_FIELDS}
    for key in ("prompt", "explanation"):
        if isinstance(fields.get(key), str):
            fields[key] = tidy_fences(fields[key].strip())
    return fields


def prepare(
    item: QuizQuestionIn,
    *,
    topic_id: int,
    allowed_types: list[str] | None,
    number: int,
    shuffle: bool = False,
    allowed_blueprints: list[str] | None = None,
) -> PreparedQuestion:
    """Validate ``item`` as a draft of its blueprint (or type) and run its deterministic checks.

    ``shuffle`` puts choice options in a prompt-seeded order, as generation does: models put
    the right answer first far more often than chance. Off for a professor's edit, which keeps
    the order they wrote.

    Raises:
        DomainRuleError: the blueprint or type is not one the course uses, the content does not
            fit its schema, or a check failed (each named, with its evidence).
    """
    label = f"Question {number}"
    if item.blueprint_id is not None:
        return _prepare_blueprint(
            item,
            topic_id=topic_id,
            allowed_blueprints=allowed_blueprints,
            label=label,
            shuffle=shuffle,
        )
    assert item.question_type is not None
    if allowed_types is not None and item.question_type.value not in allowed_types:
        raise DomainRuleError(
            f"{label} uses a question type this course does not use.",
            detail=f"{item.question_type.value} is not one of: {', '.join(allowed_types)}.",
        )
    try:
        module = get_type(item.question_type)
    except KeyError as exc:
        raise DomainRuleError(f"{label}: {item.question_type.value} is not built.") from exc

    fields = _tidy(item.content)
    try:
        draft = module.draft_model.model_validate(
            {**fields, "topic_id": topic_id, "subtopic_ids": [item.subtopic_id]}
        )
    except ValidationError as exc:
        raise DomainRuleError(
            f"{label} does not fit the {item.question_type.value} format.",
            detail=_first_error(exc),
        ) from exc
    if shuffle and isinstance(draft, MultipleChoiceDraft):
        draft = shuffle_options(draft)

    prompt, _reference, tests = prompt_fields_from_draft(draft)
    content = {k: v for k, v in build_content(draft).items() if k not in _CLAIM_FIELDS}
    try:
        failed = [c for c in module.authoring_checks(content, LocalCodeRunner()) if not c.passed]
    except CodeExecutionUnavailableError:
        # The sandbox is down: not the question's fault. Saved unchecked rather than refused.
        logger.warning("%s of a quiz was saved without its code checks: no executor.", label)
        failed = []
    if failed:
        raise _failed_checks(label, failed)
    return PreparedQuestion(
        subtopic_id=item.subtopic_id,
        question_type=item.question_type,
        prompt=prompt,
        content=content,
        tests=tests,
        explanation=str(content.get("explanation") or ""),
    )


def _prepare_blueprint(
    item: QuizQuestionIn,
    *,
    topic_id: int,
    allowed_blueprints: list[str] | None,
    label: str,
    shuffle: bool,
) -> PreparedQuestion:
    """A blueprint quiz question: the composed draft model, then stages 2-4 of the validator."""
    blueprint = BLUEPRINTS_BY_ID.get(item.blueprint_id or "")
    if blueprint is None:
        raise DomainRuleError(
            f"{label} names a blueprint that is not registered.",
            detail=f"No blueprint {item.blueprint_id!r}.",
        )
    if allowed_blueprints is None or blueprint.id not in allowed_blueprints:
        enabled = ", ".join(allowed_blueprints or []) or "none"
        raise DomainRuleError(
            f"{label} uses a question blueprint this course does not enable.",
            detail=f"{blueprint.id} is not one of: {enabled}.",
        )
    if blueprint.mode != "direct":
        raise DomainRuleError(
            f"{label} uses a computed-variant blueprint, which only a program can write.",
            detail=f"{blueprint.id} is programmatic; quiz questions use direct blueprints.",
        )
    try:
        draft = compose_draft_model(blueprint).model_validate(
            {**_tidy(item.content), "topic_id": topic_id, "subtopic_ids": [item.subtopic_id]}
        )
    except ValidationError as exc:
        raise DomainRuleError(
            f"{label} does not fit the {blueprint.id} blueprint.", detail=_first_error(exc)
        ) from exc
    if shuffle:
        content = blueprint_content(blueprint, draft)
    else:
        dumped = draft.model_dump(mode="json")
        content = {k: v for k, v in dumped.items() if k not in _CLAIM_FIELDS}
    prompt, _reference, tests = blueprint_columns(blueprint, content)
    try:
        failed = [c for c in content_checks(blueprint, content, tests) if not c.passed]
    except CodeExecutionUnavailableError:
        logger.warning("%s of a quiz was saved without its code checks: no executor.", label)
        failed = []
    if failed:
        raise _failed_checks(label, failed)
    return PreparedQuestion(
        subtopic_id=item.subtopic_id,
        question_type=compat_question_type(blueprint),
        prompt=prompt,
        content=content,
        tests=tests,
        explanation=str(content.get("explanation") or ""),
        blueprint_id=blueprint.id,
    )


def student_question(row: QuizQuestionRow) -> StudentQuizQuestionOut:
    """The question before it is answered: the shared whitelist, never an answer field.

    Seeded with the question id, so an ordering puzzle shows the same shuffle on every visit.
    A seeded shuffle of a few blocks can land on the stored (correct) order; a static quiz
    serves that order to every student forever, so it is rotated by one instead.
    """
    question_type = QuestionType(row.question_type)
    view = student_payload(
        blueprint_id=row.blueprint_id,
        question_type=question_type,
        content=row.content,
        seed=row.id,
    )
    blocks = view.blocks
    stored = (row.content or {}).get("blocks")
    if blocks and len(blocks) > 1 and isinstance(stored, list):
        stored_ids = [str(block.get("id")) for block in stored if isinstance(block, dict)]
        if [block["id"] for block in blocks] == stored_ids:
            blocks = blocks[1:] + blocks[:1]
    return StudentQuizQuestionOut(
        id=row.id,
        question_type=question_type,
        blueprint_id=row.blueprint_id,
        response_type=view.response_type,
        prompt=row.prompt,
        stimulus=view.stimulus,
        options=view.options,
        multi_select=view.multi_select,
        code=view.code,
        blocks=blocks,
        allow_indent=view.allow_indent,
        starter_code=view.starter_code,
        code_language=view.code_language,
        answer_hint=view.answer_hint,
        figure=view.figure,
        takes_unit=view.takes_unit,
        difficulty=row.difficulty,
        subtopic_id=row.subtopic_id,
    )


def mark(row: QuizQuestionRow, answer: str) -> QuizAnswerOut:
    """Mark ``answer`` with the blueprint's (or type's) grader, through the scorer the adaptive
    classroom uses. Stores nothing.

    Raises:
        DomainRuleError: the stored question cannot be marked.
        CodeExecutionUnavailableError: the answer's code could not be run.
    """
    question = Question(
        id=row.id,
        question_type=QuestionType(row.question_type),
        blueprint_id=row.blueprint_id,
        prompt=row.prompt,
        content=row.content,
        tests=row.tests,
    )
    scored = score_answer(question, answer)
    return QuizAnswerOut(
        score=scored.score,
        correct=scored.score >= MAX_SCORE,
        passed_tests=scored.passed_tests,
        total_tests=scored.total_tests,
        # The explanation is shown on its own; the grader's detail only when it adds something.
        detail=scored.detail if scored.detail and scored.detail != row.explanation else None,
        explanation=row.explanation,
        content=row.content,
    )

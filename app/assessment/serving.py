"""What a student may see of a stored question (ADR-086): the one whitelist for every payload.

The adaptive classroom (``ServedQuestionOut``) and static quizzes (``StudentQuizQuestionOut``)
both publish exactly :class:`StudentPayload`. A blueprint question is shown through its
blueprint's response module (``ResponseModule.student_view``) and the validated stimulus
(:func:`app.stimuli.stimulus_student_view`); a legacy question, without a ``blueprint_id``,
keeps its question type's view. ``content`` holds the answer key, so nothing outside these
fields ever reaches a student.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.domain.enums import QuestionType
from app.responses.base import ResponseKind

#: The response a legacy question type is answered with, so the student UI keys every
#: question, old or new, by ``response_type``.
LEGACY_RESPONSES: dict[QuestionType, ResponseKind] = {
    QuestionType.MULTIPLE_CHOICE: "multiple_choice",
    QuestionType.TRUE_FALSE: "true_false",
    QuestionType.OUTPUT_PREDICTION: "short_text",
    QuestionType.NUMERIC_RESPONSE: "numeric",
    QuestionType.EQUATION_RESPONSE: "equation",
    QuestionType.PARSONS: "ordering",
    QuestionType.CODING: "code_editor",
    QuestionType.CODE_COMPLETION: "code_editor",
    QuestionType.DEBUGGING: "code_editor",
}


@dataclass(frozen=True)
class StudentPayload:
    """Every field a student may see besides the prompt. ``blocks`` items are
    ``{"id", "text", "indent"}``; ``stimulus`` is a validated stimulus's own fields."""

    response_type: ResponseKind | None = None
    stimulus: dict[str, Any] | None = None
    options: list[str] | None = None
    multi_select: bool = False
    blocks: list[dict[str, Any]] | None = None
    allow_indent: bool = True
    starter_code: str | None = None
    code_language: str | None = None
    answer_hint: str | None = None
    takes_unit: bool | None = None
    #: Legacy questions only: the code to reason about and the figure (ADR-080).
    code: str | None = None
    figure: dict[str, Any] | None = None


def response_type_of(
    blueprint_id: str | None, question_type: QuestionType | str | None
) -> ResponseKind | None:
    """The response a question (or style) is answered with: its blueprint's, else its legacy
    type's. ``None`` for an unregistered blueprint or an unknown type."""
    if blueprint_id is not None:
        from app.assessment.blueprints import BLUEPRINTS_BY_ID

        blueprint = BLUEPRINTS_BY_ID.get(blueprint_id)
        return blueprint.response if blueprint is not None else None
    if question_type is None:
        return None
    try:
        return LEGACY_RESPONSES.get(QuestionType(question_type))
    except ValueError:
        return None


def student_payload(
    *,
    blueprint_id: str | None,
    question_type: QuestionType | str | None,
    content: dict | None,
    seed: int,
) -> StudentPayload:
    """The whitelist for one stored question (or one programmatic copy's ``content``).

    ``seed`` fixes any shuffle (ordering blocks): the attempt id in the classroom, the quiz
    question id in a quiz. An unknown blueprint or type publishes nothing but its kind.
    """
    content = content or {}
    if blueprint_id is not None:
        return _blueprint_payload(blueprint_id, content, seed)
    return _legacy_payload(question_type, content, seed)


def _blueprint_payload(blueprint_id: str, content: dict, seed: int) -> StudentPayload:
    from app.assessment.blueprints import BLUEPRINTS_BY_ID, response_options
    from app.responses import get_response
    from app.stimuli import stimulus_student_view

    blueprint = BLUEPRINTS_BY_ID.get(blueprint_id)
    if blueprint is None:
        return StudentPayload()
    view = get_response(blueprint.response).student_view(
        content, seed=seed, options=response_options(blueprint)
    )
    stimulus = (
        None if blueprint.stimulus == "none" else stimulus_student_view(content.get("stimulus"))
    )
    return StudentPayload(
        response_type=blueprint.response,
        stimulus=stimulus,
        options=view.options,
        multi_select=view.select_many,
        blocks=view.blocks,
        allow_indent=True if view.allow_indent is None else view.allow_indent,
        starter_code=view.starter_code,
        code_language=view.code_language,
        answer_hint=view.answer_hint,
        takes_unit=view.takes_unit,
    )


def _legacy_payload(
    question_type: QuestionType | str | None, content: dict, seed: int
) -> StudentPayload:
    from app.question_types import get_type

    if question_type is None:
        return StudentPayload()
    try:
        kind = QuestionType(question_type)
        view = get_type(kind).student_view(content, seed=seed)
    except (KeyError, ValueError):
        return StudentPayload()
    response = LEGACY_RESPONSES.get(kind)
    editor = response == "code_editor"
    return StudentPayload(
        response_type=response,
        options=view.options,
        blocks=view.blocks,
        # A completion stub or the code to debug is the editor's starting text, as a
        # blueprint's code stimulus is: the student edits it in place, not beside an empty box.
        starter_code=view.code if editor else None,
        code_language="python" if editor else None,
        answer_hint=view.answer_hint,
        takes_unit=view.takes_unit,
        code=None if editor else view.code,
        figure=view.figure,
    )


__all__ = ["LEGACY_RESPONSES", "StudentPayload", "response_type_of", "student_payload"]

"""Stages 2-4 of the blueprint validator (ADR-086): stimulus, response, cross-checks.

Stage 1 (grounding) is :func:`app.validation.shared.check_shared` and the grader half of
stage 3 is :func:`app.validation.gradable.check_gradable`, both shared with legacy questions.
Every check here is deterministic and carries its problems as evidence, so a generation retry
is told exactly what to fix. There is no soft pass: a blueprint that promises execution
verification fails a question whose code crashes or disagrees with its key.
"""

from __future__ import annotations

from app.assessment.blueprints import QuestionBlueprint, response_options
from app.domain.questions import QuestionCheck
from app.errors import CodeExecutionUnavailableError
from app.responses import response_checks
from app.stimuli import stimulus_checks
from app.validation.gradable import check_blueprint_gradable
from graders import ExecutorError, get_executor


def check_stimulus(blueprint: QuestionBlueprint, content: dict) -> list[QuestionCheck]:
    """Stage 2: ``content["stimulus"]`` is a showable stimulus of the blueprint's kind (or
    absent, for ``none``)."""
    return stimulus_checks(blueprint.stimulus, content)


def check_response(blueprint: QuestionBlueprint, content: dict) -> list[QuestionCheck]:
    """Stage 3 (response half): the response's own authoring checks plus an explanation."""
    return response_checks(blueprint.response, content, response_options(blueprint))


def check_cross(blueprint: QuestionBlueprint, content: dict) -> list[QuestionCheck]:
    """Stage 4: the blueprint's cross-checks tying the stimulus to the key, run through the
    shared executor.

    Raises:
        CodeExecutionUnavailableError: the executor could not run code at all. An outage says
            nothing about the question, so it is never a failed check.
    """
    if not blueprint.cross_checks:
        return []
    try:
        executor = get_executor()
        return [check for cross in blueprint.cross_checks for check in cross(content, executor)]
    except ExecutorError as error:
        raise CodeExecutionUnavailableError(
            "Code could not be run right now, so this question could not be checked.",
            detail=str(error),
        ) from error


def content_checks(
    blueprint: QuestionBlueprint,
    content: dict,
    tests: object = None,
    *,
    with_stimulus: bool = True,
) -> list[QuestionCheck]:
    """Stages 2-4 over bare ``content``: stimulus, response + gradable, cross-checks.

    The one sequence a stored blueprint question and a style's worked example both pass
    (``app/styles/checks.py``). ``with_stimulus=False`` skips stage 2 for an example whose
    stimulus is drawn only when questions are generated (an ``svg`` blueprint).

    Raises:
        CodeExecutionUnavailableError: as :func:`check_cross` and ``check_gradable``.
    """
    return [
        *(check_stimulus(blueprint, content) if with_stimulus else []),
        *check_response(blueprint, content),
        *check_blueprint_gradable(blueprint.id, content, tests),
        *check_cross(blueprint, content),
    ]

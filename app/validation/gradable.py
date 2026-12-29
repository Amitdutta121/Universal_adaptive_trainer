"""The one generic authoring check, ``gradable`` (phase 2, C8).

A question is gradable when its type module can build a grading plan from the stored content and
the plan's grader accepts the spec (``check_spec``: well-formed, the reference scores full
marks). It uses only the two registries -- :func:`app.question_types.get_type` and
:func:`graders.get_grader` -- so a type added later is checked with no change here.

Type modules keep only the checks that are not about grading (the buggy code must fail, the code
parses, an explanation is present, ...).
"""

from __future__ import annotations

from app.assessment.specs import GradingPlan, Unmarkable, plan_for_blueprint
from app.domain.questions import Question, QuestionCheck
from app.errors import CodeExecutionUnavailableError
from app.validation.report import make_check
from app.validation.runner import EVIDENCE_LIMIT
from graders import ExecutorError, SpecError, get_grader

CHECK_NAME = "gradable"
_DETAIL = "Question can be graded"


def check_gradable(question: Question, content: dict) -> list[QuestionCheck]:
    """``[gradable]`` for a blueprint question (through :func:`plan_for_blueprint`) or a built
    type; ``[]`` for a legacy question with no type or an unbuilt one.

    An unbuilt type is already reported by ``question_type_built`` (see
    :func:`app.validation.type_checks.check_type`).

    Raises:
        CodeExecutionUnavailableError: the executor could not run the reference at all. An
            outage says nothing about the question, so it is never a failed check.
    """
    if question.blueprint_id is not None:
        return check_blueprint_gradable(question.blueprint_id, content, question.tests)

    if question.question_type is None:
        return []

    from app.question_types import get_type

    try:
        module = get_type(question.question_type)
    except KeyError:
        return []

    try:
        plan = module.grading_plan(content, question.tests)
    except Unmarkable as error:
        return [_failed(f"Cannot be graded: {error}.")]
    return _check_plan(plan)


def check_blueprint_gradable(
    blueprint_id: str, content: dict, tests: object = None
) -> list[QuestionCheck]:
    """``[gradable]`` for blueprint ``content`` (a stored question or a style's example)."""
    try:
        plan = plan_for_blueprint(blueprint_id, content, tests)
    except Unmarkable as error:
        return [_failed(f"Cannot be graded: {error}.")]
    return _check_plan(plan)


def _check_plan(plan: GradingPlan) -> list[QuestionCheck]:
    """``[gradable]``: the plan's grader exists and accepts its spec (the reference scores
    full marks)."""
    try:
        grader = get_grader(plan.capability)
    except KeyError:
        return [_failed(f"No grader is built for {plan.capability!r}.")]

    try:
        issues = grader.check_spec(plan.spec)
    except SpecError as error:
        return [_failed(str(error))]
    except ExecutorError as error:
        raise CodeExecutionUnavailableError(
            "Code could not be run right now, so this question could not be checked.",
            detail=str(error),
        ) from error

    if issues:
        evidence = "\n".join(f"{issue.code}: {issue.message}" for issue in issues)
        return [_failed(evidence)]
    return [make_check(CHECK_NAME, True, _DETAIL)]


def _failed(evidence: str) -> QuestionCheck:
    return make_check(CHECK_NAME, False, _DETAIL, evidence[:EVIDENCE_LIMIT])

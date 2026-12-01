"""Turn a student's submitted answer into a 0-100 score.

Responsibility
    Grade one answer through the isolated capability graders (``graders/``, ADR-055):
    :mod:`app.assessment.specs` says which capability grades the question and with what spec,
    the grader returns 0-1, and this module reports it on the app's 0-100 scale. A testable
    programming question still scores ``passed_tests / total_tests * 100``; a naturally discrete
    question scores 0 or 100.

A malformed answer is a **wrong answer, not an error**. A student who types
``banana`` where an option index was expected has answered incorrectly; raising
would turn their mistake into a failed request and lose the attempt. Only a
question that *cannot be marked at all* -- no options, no test cases -- raises,
because that is a defect in an approved question rather than in the answer.

The behaviour is the scorer's from before the move, unchanged:
``tests/test_grader_replay.py`` replays answers through a frozen copy of the old scorer
(``tests/grading_oracle.py``) and through this one and requires identical results.

Allowed dependencies
    ``app.domain``, ``app.errors``, ``app.assessment``, ``graders``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.assessment.specs import GradingPlan, Unmarkable, plan_for, plan_for_blueprint
from app.domain.mastery import MAX_SCORE
from app.domain.questions import Question
from app.errors import CodeExecutionUnavailableError, DomainRuleError
from graders import ExecutorError, SpecError, get_grader

logger = logging.getLogger(__name__)

#: Capabilities whose result is a fraction of tests, reported with test counts.
_TESTED_CAPABILITIES = frozenset({"code.python.tests"})
#: Capabilities whose "could not read your answer" message is shown to the student, ahead of the
#: explanation. Only those with no stored history: the older ones keep exactly the feedback they
#: gave before the move to ``graders/`` (the replay requires it).
_SHOWS_FORMAT_ERROR = frozenset({"quantity.units", "symbolic.expression_equivalence"})


@dataclass(frozen=True)
class ScoredAnswer:
    """What one submitted answer was worth."""

    score: float
    #: Populated only for executable types, so a 60 is readable as 3/5 rather
    #: than 6/10. ``None`` for discrete types, which have no test fraction.
    passed_tests: int | None = None
    total_tests: int | None = None
    #: What to show the student afterwards: failing-test evidence for an
    #: executable type, the author's explanation for a discrete one.
    detail: str | None = None


def _unmarkable(question: Question, what: str) -> DomainRuleError:
    return DomainRuleError(
        "This question cannot be marked, so it should not have been served.",
        detail=f"Question {question.id}: {what}.",
    )


def _plan(question: Question) -> GradingPlan:
    """A blueprint question (ADR-086) is graded by its blueprint's response; a legacy one, by
    its question type. ``question.content`` is the served copy's for a programmatic question.
    """
    content = question.content or {}
    if question.blueprint_id is not None:
        return plan_for_blueprint(question.blueprint_id, content, question.tests)
    assert question.question_type is not None
    return plan_for(question.question_type, content, question.tests)


#: Blind-guess rate by response format (ADR-099): a written answer is 0, a one-answer choice is
#: 1 / its options (see :func:`chance_of_guessing`).
_FIXED_CHANCE = {"true_false": 0.5, "multiple_select": 0.0}
_CHOICE = {"multiple_choice"}
_WRITTEN = {
    "short_text",
    "numeric",
    "equation",
    "ordering",
    "code_editor",
    "output_prediction",
    "code_completion",
    "coding",
    "debugging",
    "parsons",
    "numeric_response",
    "equation_response",
}


def chance_of_guessing(question: Question) -> float | None:
    """How often a student who does not know the answer gets it right by chance alone.

    From the blueprint's response when it has one (a multiple-select blueprint is stored as
    multiple choice), else from the legacy question type. ``None`` for an unknown format.
    """
    kind: str | None = None
    if question.blueprint_id is not None:
        from app.assessment.blueprints import BLUEPRINTS_BY_ID

        blueprint = BLUEPRINTS_BY_ID.get(question.blueprint_id)
        kind = blueprint.response if blueprint is not None else None
    if kind is None and question.question_type is not None:
        kind = str(question.question_type)
    if kind in _FIXED_CHANCE:
        return _FIXED_CHANCE[kind]
    if kind in _CHOICE:
        options = (question.content or {}).get("options")
        return 1.0 / len(options) if isinstance(options, list) and len(options) >= 2 else 0.25
    if kind in _WRITTEN:
        return 0.0
    return None


def score_answer(question: Question, answer: str) -> ScoredAnswer:
    """Score ``answer`` against ``question``.

    Raises:
        DomainRuleError: if the question carries no assessment format, or its
            stored content is missing what marking requires.
        CodeExecutionUnavailableError: the answer's code could not be run at all.
    """
    if question.blueprint_id is None and question.question_type is None:
        raise DomainRuleError(
            "This question has no assessment format, so an answer cannot be scored.",
            detail=f"Question {question.id}.",
        )
    try:
        plan = _plan(question)
    except Unmarkable as reason:
        raise _unmarkable(question, str(reason)) from reason

    problem = plan.check_answer(answer) if plan.check_answer is not None else None
    if problem is not None:
        logger.info("Rejected an answer to question %s before grading: %s", question.id, problem)
        cases = plan.spec.get("tests")
        return ScoredAnswer(
            score=0.0,
            passed_tests=0 if plan.capability in _TESTED_CAPABILITIES else None,
            total_tests=len(cases)
            if plan.capability in _TESTED_CAPABILITIES and isinstance(cases, list)
            else None,
            detail=problem,
        )

    try:
        grader = get_grader(plan.capability)
    except KeyError as reason:
        raise _unmarkable(question, f"no grader is built for {plan.capability}") from reason
    try:
        result = grader.grade(plan.spec, plan.rewrite_answer(answer))
    except SpecError as reason:
        raise _unmarkable(question, str(reason)) from reason
    except ExecutorError as reason:
        # The sandbox could not run the answer. Not the student's fault: raise before anything
        # is recorded, so the attempt stays open and can be resubmitted. The reason names the
        # sandbox, so it is logged, not sent to the student.
        logger.error("Could not run an answer to question %s: %s", question.id, reason)
        raise CodeExecutionUnavailableError(
            "Your answer could not be run right now. Please submit it again in a moment.",
            detail=f"Question {question.id}.",
        ) from reason

    score = result.score * MAX_SCORE
    if plan.capability in _TESTED_CAPABILITIES:
        passed = sum(1 for test in result.tests if test.passed)
        logger.info(
            "Scored question %s: %s/%s tests passed.", question.id, passed, len(result.tests)
        )
        return ScoredAnswer(
            score=score,
            passed_tests=passed,
            total_tests=len(result.tests),
            detail=result.feedback,
        )
    detail = result.feedback
    if result.format_error and plan.capability in _SHOWS_FORMAT_ERROR:
        detail = f"{result.format_error} {detail}" if detail else result.format_error
    return ScoredAnswer(score=score, detail=detail)


__all__ = ["ScoredAnswer", "chance_of_guessing", "score_answer"]

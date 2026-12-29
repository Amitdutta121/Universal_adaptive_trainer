"""Orchestrate deterministic validation checks for one question."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.assessment.blueprints import BLUEPRINTS_BY_ID
from app.domain.questions import Question, QuestionCheck, QuestionValidationReport
from app.validation.blueprint_checks import content_checks
from app.validation.gradable import check_gradable
from app.validation.report import make_check
from app.validation.runner import LocalCodeRunner
from app.validation.shared import check_shared
from app.validation.type_checks import check_type


class DeterministicQuestionValidator:
    """Run grounding and assessment-format checks without an LLM.

    A question with a ``blueprint_id`` (ADR-086) runs the four blueprint stages: grounding,
    stimulus, response + gradable, cross-checks. A legacy question without one keeps the
    ``question_type`` checks.
    """

    def __init__(self, session: Session | None = None) -> None:
        self._session = session

    def validate(self, question: Question) -> QuestionValidationReport:
        """Return the complete deterministic report for ``question``."""
        checks = check_shared(question, self._session)
        content = question.content
        if content is None:
            checks.append(
                make_check(
                    "content_unreadable",
                    False,
                    "Question content is readable",
                )
            )
            return QuestionValidationReport(question_id=question.id, checks=checks)

        if question.blueprint_id is not None:
            checks.extend(_blueprint_stages(question, content))
        else:
            checks.extend(check_type(question, content, LocalCodeRunner()))
            checks.extend(check_gradable(question, content))
        return QuestionValidationReport(question_id=question.id, checks=checks)


def _blueprint_stages(question: Question, content: dict) -> list[QuestionCheck]:
    """Stages 2-4 for a blueprint question. An unregistered blueprint is already failed by
    stage 1 (``allowed_blueprint``) and has nothing further to check against."""
    blueprint = BLUEPRINTS_BY_ID.get(question.blueprint_id or "")
    if blueprint is None:
        return []
    return content_checks(blueprint, content, question.tests)

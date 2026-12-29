"""Which quizzes are steps of the learning study, per course (ADR-106).

The server decides this, never the request: a study quiz's questions are served, marked and run
only for a participant who has reached that step, and every answer is recorded. Keep in step
with ``frontend/src/app/students/study/study-config.ts`` (``tests/test_study_access.py`` checks).
"""

from __future__ import annotations

from app.errors import DomainRuleError
from app.persistence.models import StudyParticipantRow
from app.study.accounts import STUDY_STEPS
from app.study.data import StudyPhase

#: ``course_id -> quiz_id -> phase``.
STUDY_QUIZZES: dict[int, dict[int, StudyPhase]] = {
    27: {10: "pretest", 11: "posttest", 9: "practice"},
}


#: The steps that measure learning: a participant never sees their mark or the answer key.
UNMARKED_PHASES: frozenset[StudyPhase] = frozenset({"pretest", "posttest"})


def phase_of(course_id: int, quiz_id: int) -> StudyPhase | None:
    """The study step this quiz is, or ``None`` for an ordinary quiz."""
    return STUDY_QUIZZES.get(course_id, {}).get(quiz_id)


def require_step_open(participant: StudyParticipantRow, phase: StudyPhase) -> None:
    """Refuse a study quiz until every step before it is done, as the study page does."""
    done = participant.steps or {}
    if not all(done.get(step) for step in STUDY_STEPS[: STUDY_STEPS.index(phase)]):
        raise DomainRuleError("Finish the earlier study steps first.")

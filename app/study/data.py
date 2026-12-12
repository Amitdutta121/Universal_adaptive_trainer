"""What the learning study records about each participant, and its research exports (ADR-091).

Recorded:

- ``study_participants``: the account, the arm and when each step was completed.
- ``study_responses``: the answer to each study quiz question (pre-test, post-test, static
  practice). Each question is answered once; the first answer stands.
- The adaptive arm's practice is the classroom's own record (``training_sessions``,
  ``student_attempts``, ``tutorial_block_views``) of the participant's classroom learner.

The exports are keyed by participant code only. Username and email stay in the database and
never appear in an export, so the files can be analysed and shared as pseudonymised data.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.models import (
    QuizQuestionRow,
    StudentAttemptRow,
    StudyParticipantRow,
    StudyResponseRow,
    TrainingSessionRow,
    TutorialBlockViewRow,
)
from app.quizzes.schemas import QuizAnswerOut
from app.study.accounts import STUDY_STEPS, step_completed_at

StudyPhase = Literal["pretest", "posttest", "practice"]


def record_response(
    session: Session,
    participant: StudyParticipantRow,
    phase: StudyPhase,
    question: QuizQuestionRow,
    answer: str,
    mark: QuizAnswerOut,
    seconds_on_question: float | None = None,
) -> StudyResponseRow:
    """Store the participant's answer to ``question`` with its mark, and when it was shown
    (now minus the time the page reports the question was on screen)."""
    now = datetime.now(UTC)
    row = StudyResponseRow(
        created_at=now,
        shown_at=None
        if seconds_on_question is None
        else now - timedelta(seconds=seconds_on_question),
        participant_id=participant.id,
        phase=phase,
        quiz_id=question.quiz_id,
        quiz_title=question.quiz.title,
        quiz_question_id=question.id,
        subtopic_id=question.subtopic_id,
        question_type=question.question_type,
        difficulty=question.difficulty,
        answer=answer,
        score=mark.score,
        correct=mark.correct,
        passed_tests=mark.passed_tests,
        total_tests=mark.total_tests,
    )
    session.add(row)
    return row


def recorded_response(
    session: Session, participant: StudyParticipantRow, question_id: int
) -> StudyResponseRow | None:
    """The participant's answer to this question, when they have already given one."""
    return session.scalar(
        select(StudyResponseRow).where(
            StudyResponseRow.participant_id == participant.id,
            StudyResponseRow.quiz_question_id == question_id,
        )
    )


def _iso(value: datetime | None) -> str:
    """ISO-8601 in UTC with its offset; SQLite hands datetimes back without one."""
    if value is None:
        return ""
    return (value if value.tzinfo else value.replace(tzinfo=UTC)).isoformat()


def _seconds_between(start: datetime | None, end: datetime | None) -> float | str:
    """Seconds from ``start`` to ``end`` to the millisecond, or ``""`` when either is unknown."""
    if start is None or end is None:
        return ""
    aware = lambda v: v if v.tzinfo else v.replace(tzinfo=UTC)  # noqa: E731
    return round((aware(end) - aware(start)).total_seconds(), 3)


def _csv(header: Sequence[str], rows: Iterable[Sequence[Any]]) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    for row in rows:
        writer.writerow(["" if value is None else value for value in row])
    return out.getvalue()


def _participants(session: Session, course_id: int) -> list[StudyParticipantRow]:
    return list(
        session.scalars(
            select(StudyParticipantRow)
            .where(StudyParticipantRow.course_id == course_id)
            .order_by(StudyParticipantRow.id)
        )
    )


def participants_csv(session: Session, course_id: int) -> str:
    """One row per participant: arm, signup time and when each step was completed."""
    steps = [f"{step}_completed_at" for step in STUDY_STEPS]
    header = ["participant_code", "arm", "signed_up_at", *steps]
    rows = (
        [p.code, p.arm, _iso(p.created_at), *(step_completed_at(p, s) for s in STUDY_STEPS)]
        for p in _participants(session, course_id)
    )
    return _csv(header, rows)


def responses_csv(session: Session, course_id: int) -> str:
    """Every pre-test, post-test and static-practice answer, oldest first."""
    header = [
        "participant_code",
        "arm",
        "phase",
        "quiz_id",
        "quiz_title",
        "quiz_question_id",
        "subtopic_id",
        "question_type",
        "difficulty",
        "score",
        "correct",
        "passed_tests",
        "total_tests",
        "shown_at",
        "answered_at",
        "seconds_on_question",
        "answer",
    ]
    stmt = (
        select(StudyResponseRow, StudyParticipantRow)
        .join(StudyParticipantRow, StudyResponseRow.participant_id == StudyParticipantRow.id)
        .where(StudyParticipantRow.course_id == course_id)
        .order_by(StudyResponseRow.created_at, StudyResponseRow.id)
    )
    rows = (
        [
            p.code,
            p.arm,
            r.phase,
            r.quiz_id,
            r.quiz_title,
            r.quiz_question_id,
            r.subtopic_id,
            r.question_type,
            r.difficulty,
            r.score,
            int(r.correct),
            r.passed_tests,
            r.total_tests,
            _iso(r.shown_at),
            _iso(r.created_at),
            _seconds_between(r.shown_at, r.created_at),
            r.answer,
        ]
        for r, p in session.execute(stmt).all()
    )
    return _csv(header, rows)


def adaptive_practice_csv(session: Session, course_id: int) -> str:
    """The adaptive arm's practice: every question its learners were served, in order."""
    header = [
        "participant_code",
        "training_session_id",
        "session_started_at",
        "session_ended_at",
        "focus_topic_id",
        "item_id",
        "position",
        "question_id",
        "subtopic_id",
        "requested_difficulty",
        "served_difficulty",
        "served_at",
        "answered_at",
        "score",
        "passed_tests",
        "total_tests",
        "mastery_before",
        "mastery_after",
        "answer",
    ]
    learners = {p.student_id: p.code for p in _participants(session, course_id) if p.student_id}
    if not learners:
        return _csv(header, [])
    stmt = (
        select(StudentAttemptRow, TrainingSessionRow)
        .join(TrainingSessionRow, StudentAttemptRow.session_id == TrainingSessionRow.id)
        .where(StudentAttemptRow.student_id.in_(learners))
        .order_by(StudentAttemptRow.student_id, TrainingSessionRow.id, StudentAttemptRow.ordinal)
    )
    rows = (
        [
            learners[a.student_id],
            t.id,
            _iso(t.created_at),
            _iso(t.ended_at),
            t.focus_topic_id,
            a.id,
            a.ordinal,
            a.question_id,
            a.subtopic_id,
            a.requested_difficulty,
            a.served_difficulty,
            _iso(a.created_at),
            _iso(a.answered_at),
            a.score,
            a.passed_tests,
            a.total_tests,
            a.mastery_before,
            a.mastery_after,
            a.answer,
        ]
        for a, t in session.execute(stmt).all()
    )
    return _csv(header, rows)


def tutorial_views_csv(session: Session, course_id: int) -> str:
    """The adaptive arm's feedback: every tutorial block shown to its learners, in order.

    ``moment`` is ``before`` (pre-teaching ahead of a topic's first question) or ``after`` (on
    the result of an answered question); ``recipe_id`` names the kind of tutorial (for example
    a short tutorial or a worked example), which is how the level of detail adapts.
    ``next_correct`` is whether the learner's next answer on that subtopic was correct.
    """
    header = [
        "participant_code",
        "training_session_id",
        "item_id",
        "subtopic_id",
        "moment",
        "recipe_id",
        "block_id",
        "shown_at",
        "next_correct",
    ]
    learners = {p.student_id: p.code for p in _participants(session, course_id) if p.student_id}
    if not learners:
        return _csv(header, [])
    stmt = (
        select(TutorialBlockViewRow, StudentAttemptRow)
        .join(StudentAttemptRow, TutorialBlockViewRow.attempt_id == StudentAttemptRow.id)
        .where(StudentAttemptRow.student_id.in_(learners))
        .order_by(StudentAttemptRow.student_id, TutorialBlockViewRow.id)
    )
    rows = (
        [
            learners[a.student_id],
            v.session_id,
            v.attempt_id,
            v.subtopic_id,
            v.moment,
            v.recipe_id,
            v.block_id,
            _iso(v.created_at),
            "" if v.next_correct is None else int(v.next_correct),
        ]
        for v, a in session.execute(stmt).all()
    )
    return _csv(header, rows)

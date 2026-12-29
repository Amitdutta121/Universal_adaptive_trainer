"""Student endpoints: enrol a learner, run a training session, read progress.

The student half of the application (ADR-041). Everything a student does goes
through :class:`~app.adaptive.service.AdaptiveTrainingEngine`; this module only
translates between HTTP and that engine, and assembles the read-only progress
view from the repositories.

The two loops stay separate here as everywhere else: nothing in this module
touches judges, reviews or learned instructions, and nothing a student does
feeds professor preference (ADR-001).

This module mixes two audiences, unlike every other router under
``routes/api``: a student reaches ``/api/students`` (enrol),
``/api/students/resume`` (return as an existing learner),
``/api/training-sessions`` (start/serve/answer/end) and ``/api/attempts``
anonymously by link
(``/students/join/session/{id}`` on the frontend), plus the one frozen-set read
that powers the join lobby (``/students/join?set=...``), so those stay public.
Only the professor-facing reads -- listing students, one student's detail and
progress, and listing a student's sessions -- carry
``Depends(current_active_user)``.

Public is not open, though (ADR-060): every call about one run or attempt, and starting a
run, must carry the learner's ``resume_token`` in ``X-Student-Token``. Run and attempt ids
are sequential, so without it an edited URL would reach another learner's run -- and
through it another professor's course. A run that is not the token holder's is the same
404 as one that does not exist.

In header mode (ADR-105) none of this is anonymous: every route here needs the gateway identity,
and a learner belongs to the gateway user who enrolled it (ADR-106).
"""

from __future__ import annotations

import logging
import secrets
from collections import Counter
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.adaptive import AdaptiveTrainingEngine
from app.adaptive.inventory import StudentBank, is_live_set
from app.adaptive.service import FOCUS_QUESTION_LIMIT, attempt_variant
from app.assessment.run import RunCodeOut, RunCodeRequest, run_student_code
from app.assessment.serving import student_payload
from app.auth.backend import current_active_user
from app.auth.headers import GatewayIdentity
from app.coverage import get_prod_question_set, get_taxonomy_question_set
from app.domain.enums import RoundStatus
from app.domain.mastery import difficulty_for_mastery, mastery_band
from app.errors import (
    ActiveSessionExistsError,
    AdaptiveTrainerError,
    DomainRuleError,
    FocusCompletedError,
    NoQuestionAvailableError,
    NotFoundError,
    QuestionGeneratingError,
)
from app.generation.live import next_for_session, prefetch_next, run_live_job
from app.generation.refill import plan_refill, schedule_refill
from app.jobs.queue import JobQueue, JobQueueDep
from app.persistence.models import (
    LiveQuestionJobRow,
    StudentAttemptRow,
    StudentRow,
    StudentTopicMasteryRow,
    StudyParticipantRow,
    TopicRow,
    TrainingSessionRow,
)
from app.persistence.repositories import (
    CurriculumRepository,
    QuestionRepository,
    QuestionSetRepository,
    QuestionSetupRepository,
    StudentAttemptRepository,
    StudentRepository,
    StudentStateRepository,
    TrainingSessionRepository,
)
from app.tutorials.live import LiveQueue
from app.tutorials.serving import blocks_after_answer, preteach_blocks
from app.web.routes.api.deps import CourseScope, DbSession, ensure_in_course
from app.web.routes.api.schemas import (
    AnsweredOut,
    AnswerRequest,
    AttemptOut,
    ClassroomSyllabusOut,
    ClassroomTopicOut,
    ClassSummaryOut,
    ClassTrendAttemptOut,
    ClassWeaknessCellOut,
    ClassWeaknessStudentOut,
    CreateStudentRequest,
    QuestionDetail,
    QuestionSetOut,
    ResumeStudentRequest,
    ServedQuestionOut,
    StartTrainingSessionRequest,
    StudentIdentityOut,
    StudentListResponse,
    StudentOut,
    StudentProgressOut,
    StudentResumeOut,
    StudentRosterRowOut,
    StudentTutorialBlockOut,
    SubtopicWeaknessOut,
    TopicMasteryOut,
    TrainingSessionListResponse,
    TrainingSessionOut,
)
from app.web.routes.api.student_access import StudentIdentity, limit_code_runs, student_identity

logger = logging.getLogger(__name__)

router = APIRouter(tags=["students"], dependencies=[Depends(student_identity)])

#: How many recent attempts a progress view carries.
RECENT_ATTEMPTS = 25

#: Default roster page size. The client can ask for up to 100.
ROSTER_PAGE_SIZE = 20

#: Cap on cohort weakness cells returned, matching the client heatmap.
WEAKNESS_CELLS = 48

#: The header a student's browser sends its ``resume_token`` in (ADR-060).
STUDENT_HEADER = "X-Student-Token"


def _by_token(
    session: DbSession, identity: GatewayIdentity | None, token: str
) -> StudentRow | None:
    """The token's learner. In header mode only for the gateway user it belongs to; a learner
    from before ADR-106 belongs to the first user who presents its token."""
    learner = StudentRepository(session).get_by_resume_token(token)
    if learner is None or identity is None:
        return learner
    if learner.external_id is None:
        learner.external_id = identity.external_id
        session.commit()
    return learner if learner.external_id == identity.external_id else None


def _learner(
    session: DbSession,
    identity: StudentIdentity,
    x_student_token: Annotated[str | None, Header(alias=STUDENT_HEADER)] = None,
) -> StudentRow | None:
    """The learner whose token the request carries, or ``None`` for a missing/unknown one."""
    return _by_token(session, identity, x_student_token or "")


#: The learner making a public student-flow request; ``None`` when the token is no one's.
Learner = Annotated[StudentRow | None, Depends(_learner)]


def _own_run(session: DbSession, learner: StudentRow | None, run_id: int) -> TrainingSessionRow:
    """The run, or the same 404 as a missing one unless it is the token holder's."""
    run = TrainingSessionRepository(session).get(run_id)
    if learner is None or run.student_id != learner.id:
        raise NotFoundError(f"Training session {run_id} was not found.")
    return run


def _own_attempt(
    session: DbSession, learner: StudentRow | None, attempt_id: int
) -> StudentAttemptRow:
    """The attempt, or the same 404 as a missing one unless it is the token holder's."""
    attempt = StudentAttemptRepository(session).get(attempt_id)
    if learner is None or attempt.student_id != learner.id:
        raise NotFoundError(f"Attempt {attempt_id} was not found.")
    return attempt


def _student_ids_in(
    session: DbSession, course: int | None, curriculum_version_id: int | None
) -> set[int] | None:
    """The students the roster may show: the course's, narrowed to one taxonomy's when given.

    ``None`` means no restriction, which only an unscoped (test-suite) request gets.
    """
    sessions = TrainingSessionRepository(session)
    allowed: set[int] | None = None
    if course is not None:
        allowed = sessions.student_ids_for_course(course)
    if curriculum_version_id is not None:
        version = CurriculumRepository(session).get_version(curriculum_version_id)
        ensure_in_course(version.course_id, course, f"Curriculum version {curriculum_version_id}")
        in_version = sessions.student_ids_for_curriculum_version(curriculum_version_id)
        allowed = in_version if allowed is None else allowed & in_version
    return allowed


def _student_in_course(session: DbSession, student_id: int, course: int | None) -> StudentRow:
    """The student, or a 404 when they have never run a session in the request's course."""
    row = StudentRepository(session).get(student_id)
    if course is not None and student_id not in TrainingSessionRepository(
        session
    ).student_ids_for_course(course):
        raise NotFoundError(f"Student {student_id} does not exist.")
    return row


def _aware(value: datetime) -> datetime:
    """SQLite hands back naive datetimes; compare them in UTC."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


#: Roster columns a client may sort by. Absent sort keeps the repository's name order.
RosterSort = Literal["name", "email", "answered", "average", "last_active", "enrolled"]


def _sort_roster(
    rows: list[StudentRow],
    stats: dict[int, Any],
    sort: RosterSort,
    order: Literal["asc", "desc"],
) -> list[StudentRow]:
    """Order matched learners by one column. Learners with no value for it
    (never answered, so no average or last activity) sit last either way."""

    def value(row: StudentRow) -> Any:
        stat = stats.get(row.id)
        if sort == "name":
            return row.display_name.casefold()
        if sort == "email":
            return row.email.casefold()
        if sort == "answered":
            return stat.answered_count if stat else 0
        if sort == "average":
            return stat.average_score if stat else None
        if sort == "last_active":
            return _aware(stat.last_activity_at) if stat and stat.last_activity_at else None
        return _aware(row.created_at)

    present = [row for row in rows if value(row) is not None]
    missing = [row for row in rows if value(row) is None]
    present.sort(key=value, reverse=order == "desc")
    return present + missing


def _passes_score(average: float | None, band: str) -> bool:
    if band == "all":
        return True
    if average is None:
        return False
    if band == "lt50":
        return average < 50
    if band == "50to70":
        return 50 <= average < 70
    if band == "70to85":
        return 70 <= average < 85
    if band == "85plus":
        return average >= 85
    return True


def _passes_answered(count: int, band: str) -> bool:
    if band == "all":
        return True
    if band == "0":
        return count == 0
    if band == "1to5":
        return 1 <= count <= 5
    if band == "6to20":
        return 6 <= count <= 20
    if band == "21plus":
        return count >= 21
    return True


def _passes_activity(last_activity: datetime | None, band: str, *, now: datetime) -> bool:
    if band == "all":
        return True
    if last_activity is None:
        return band == "inactive"
    age_days = (now - _aware(last_activity)).total_seconds() / 86400
    if band == "today":
        return age_days < 1
    if band == "last7":
        return age_days <= 7
    if band == "last30":
        return age_days <= 30
    if band == "inactive":
        return age_days > 30
    return True


@router.get("/question-sets/prod", response_model=QuestionSetOut)
def get_prod_classroom(session: DbSession) -> QuestionSetOut:
    """The current production classroom snapshot behind the stable join link."""
    return QuestionSetOut.from_row(get_prod_question_set(session), is_prod=True)


@router.get("/question-sets/taxonomy/{curriculum_version_id}", response_model=QuestionSetOut)
def get_taxonomy_classroom(session: DbSession, curriculum_version_id: int) -> QuestionSetOut:
    """The snapshot behind a taxonomy's classroom link; public, like the join page.

    404 until the professor has created the link for this taxonomy.
    """
    return QuestionSetOut.from_row(get_taxonomy_question_set(session, curriculum_version_id))


@router.get("/question-sets/{set_version_id}", response_model=QuestionSetOut)
def get_question_set(session: DbSession, set_version_id: int) -> QuestionSetOut:
    """One frozen set, public so an anonymous join link can describe itself."""
    return QuestionSetOut.from_row(QuestionSetRepository(session).get(set_version_id))


@router.get("/question-sets/{set_version_id}/syllabus", response_model=ClassroomSyllabusOut)
def classroom_syllabus(
    session: DbSession, learner: Learner, set_version_id: int
) -> ClassroomSyllabusOut:
    """The classroom's topics, for Learn on one topic (ADR-085).

    Public like the join lobby. With the learner's token, each topic carries their mastery.
    Subtopics are not listed: within a topic the engine picks them by weakness. A topic is
    available when the set can serve one of its subtopics, or when the classroom writes
    questions live and the setup has a style approved for one.
    """
    frozen = QuestionSetRepository(session).get(set_version_id)
    if frozen.curriculum_version_id is None:
        raise NotFoundError("This classroom has no syllabus.")
    questions = StudentBank(session).questions(set_version_id)
    writable: set[int] = set()
    if is_live_set(frozen):
        setup = QuestionSetupRepository(session).current(frozen.curriculum_version_id)
        if setup is not None:
            writable = {int(key) for key, styles in (setup.approved_styles or {}).items() if styles}
    mastery: dict[int, float] = {}
    if learner is not None:
        mastery = {
            row.topic_id: row.p_known
            for row in session.scalars(
                select(StudentTopicMasteryRow).where(
                    StudentTopicMasteryRow.student_id == learner.id
                )
            )
        }
    version = CurriculumRepository(session).get_with_tree(frozen.curriculum_version_id)
    topics = []
    for topic in version.topics:
        subtopic_ids = {sub.id for sub in topic.subtopics}
        count = sum(1 for q in questions if subtopic_ids & set(q.subtopic_ids))
        topics.append(
            ClassroomTopicOut(
                id=topic.id,
                name=topic.name,
                question_count=count,
                available=count > 0 or bool(subtopic_ids & writable),
                mastery=mastery.get(topic.id),
            )
        )
    return ClassroomSyllabusOut(
        set_version_id=set_version_id, question_limit=FOCUS_QUESTION_LIMIT, topics=topics
    )


def _focus_topic(session: DbSession, frozen, topic_id: int) -> TopicRow:
    """The topic a focused run learns, which must be in the classroom's syllabus."""
    topic = session.get(TopicRow, topic_id)
    if topic is None or topic.curriculum_version_id != frozen.curriculum_version_id:
        raise NotFoundError(f"Topic {topic_id} is not in this classroom.")
    return topic


@router.get(
    "/students",
    response_model=StudentListResponse,
    dependencies=[Depends(current_active_user)],
)
def list_students(
    session: DbSession,
    course: CourseScope,
    search: str = "",
    score: str = "all",
    answered: str = "all",
    activity: str = "all",
    curriculum_version_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(ROSTER_PAGE_SIZE, ge=1, le=100),
    sort: RosterSort | None = None,
    order: Literal["asc", "desc"] = "asc",
) -> StudentListResponse:
    """One page of the roster, filtered server-side (ADR-041 keeps it read-only).

    The score, answered and activity filters run off one grouped pass over the
    attempt table -- :meth:`StudentAttemptRepository.stats_by_student` -- rather
    than a progress fetch per learner, so the cost no longer grows with the
    cohort. ``total`` is the count *after* filtering, so the client can size its
    page controls.

    ``curriculum_version_id`` narrows to students with at least one session on a
    set built from that taxonomy (see
    :meth:`TrainingSessionRepository.student_ids_for_curriculum_version`) -- a
    student is never tagged with a taxonomy directly, only a frozen set is.

    ``sort``/``order`` order the whole matched set before it is paged, so a
    sorted column is sorted across pages, not just within one.
    """
    students = StudentRepository(session)
    attempts = StudentAttemptRepository(session)
    stats = attempts.stats_by_student()
    now = datetime.now(UTC)
    allowed_ids = _student_ids_in(session, course, curriculum_version_id)

    matched = []
    for row in students.search(search):
        if allowed_ids is not None and row.id not in allowed_ids:
            continue
        stat = stats.get(row.id)
        average = stat.average_score if stat else None
        answered_count = stat.answered_count if stat else 0
        last_activity = stat.last_activity_at if stat else None
        if (
            _passes_score(average, score)
            and _passes_answered(answered_count, answered)
            and _passes_activity(last_activity, activity, now=now)
        ):
            matched.append(row)

    if sort is not None:
        matched = _sort_roster(matched, stats, sort, order)

    start = (page - 1) * page_size
    page_rows = matched[start : start + page_size]
    series = attempts.scored_series_for([row.id for row in page_rows])

    return StudentListResponse(
        students=[
            StudentRosterRowOut(
                id=row.id,
                display_name=row.display_name,
                email=row.email,
                created_at=row.created_at,
                answered_count=stats[row.id].answered_count if row.id in stats else 0,
                average_score=stats[row.id].average_score if row.id in stats else None,
                last_activity_at=stats[row.id].last_activity_at if row.id in stats else None,
                score_series=series.get(row.id, []),
            )
            for row in page_rows
        ],
        total=len(matched),
        page=page,
        page_size=page_size,
    )


@router.get(
    "/students/class-summary",
    response_model=ClassSummaryOut,
    dependencies=[Depends(current_active_user)],
)
def class_summary(
    session: DbSession, course: CourseScope, curriculum_version_id: int | None = None
) -> ClassSummaryOut:
    """Cohort-wide figures for the roster's aggregate cards.

    Independent of which roster page is open: the class trend graph and the
    weakness heatmap are about the whole class, so they get their own request
    instead of being rebuilt from whatever page of learners happens to be loaded.

    ``curriculum_version_id``, when given, scopes both the trend and the
    heatmap to that taxonomy -- the same filter the roster's own dropdown
    applies to the student list (see :func:`list_students`).
    """
    students = StudentRepository(session)
    attempts = StudentAttemptRepository(session)
    state = StudentStateRepository(session)
    curriculum = CurriculumRepository(session)

    allowed_ids = _student_ids_in(session, course, curriculum_version_id)
    roster = [row for row in students.search("") if allowed_ids is None or row.id in allowed_ids]
    scored = attempts.scored_attempts_all(curriculum_version_id, course_id=course)
    weakness_rows = state.list_weakness_all(curriculum_version_id, course_id=course)

    names = {row.id: row.display_name for row in roster}
    # Scored answers in this scope only, like the trend: a student's answers in another course
    # are not "answered" here.
    answered_by_student = Counter(attempt.student_id for attempt in scored)
    labels = curriculum.subtopic_labels_for([row.subtopic_id for row in weakness_rows])

    buckets: dict[int, list[tuple[int, float]]] = {}
    for row in weakness_rows:
        buckets.setdefault(row.subtopic_id, []).append((row.student_id, row.weakness))

    cells: list[ClassWeaknessCellOut] = []
    for subtopic_id, entries in buckets.items():
        label = labels.get(subtopic_id, (None, None))
        affected = sorted(
            (
                ClassWeaknessStudentOut(
                    id=student_id,
                    name=names.get(student_id, f"Student {student_id}"),
                    weakness=weakness,
                    answered=answered_by_student.get(student_id, 0),
                )
                for student_id, weakness in entries
            ),
            key=lambda item: item.weakness,
            reverse=True,
        )
        cells.append(
            ClassWeaknessCellOut(
                subtopic_id=subtopic_id,
                subtopic_name=label[0] or f"Subtopic {subtopic_id} (removed)",
                topic_name=label[1] or "—",
                average_weakness=sum(weakness for _, weakness in entries) / len(entries),
                student_count=len(entries),
                affected=affected,
            )
        )
    cells.sort(key=lambda cell: (cell.average_weakness, cell.student_count), reverse=True)

    measured = {student_id for student_id, count in answered_by_student.items() if count}
    measured.update(row.student_id for row in weakness_rows)
    # The answer counts span every course; only this roster's students are measured here.
    measured &= {row.id for row in roster}
    all_scores = [attempt.score for attempt in scored]

    return ClassSummaryOut(
        student_count=len(roster),
        measured_students=len(measured),
        average_score=sum(all_scores) / len(all_scores) if all_scores else None,
        scored_attempts=[
            ClassTrendAttemptOut(
                student_id=attempt.student_id,
                score=attempt.score,
                answered_at=attempt.answered_at,
                created_at=attempt.created_at,
                ordinal=attempt.ordinal,
            )
            for attempt in scored
        ],
        weakness_cells=cells[:WEAKNESS_CELLS],
    )


@router.post("/students", response_model=StudentIdentityOut, status_code=status.HTTP_201_CREATED)
def create_student(
    session: DbSession, payload: CreateStudentRequest, identity: StudentIdentity = None
) -> StudentIdentityOut:
    """Enrol a learner.

    Takes a name and a contact email. Names are unique because the picker is by
    name, so a duplicate would attach one learner's mastery to another. That is
    reported as a rule violation rather than left to surface as a database error.
    The email is validated for shape only and not required to be distinct.

    The response carries the learner's ``resume_token``: the browser that
    enrolled them stores it and presents it to ``POST /students/resume`` to come
    back as the same learner instead of colliding on the unique name.

    In header mode a gateway user has one learner here, with their gateway email: enrolling
    again returns it (ADR-106). Their study learner is separate, so study practice stays clean.
    """
    students = StudentRepository(session)
    if identity is not None:
        existing = session.scalar(
            select(StudentRow)
            .where(
                StudentRow.external_id == identity.external_id,
                StudentRow.id.not_in(
                    select(StudyParticipantRow.student_id).where(
                        StudyParticipantRow.student_id.is_not(None)
                    )
                ),
            )
            .order_by(StudentRow.id)
            .limit(1)
        )
        if existing is not None:
            return StudentIdentityOut.from_row(existing)
    name = payload.display_name.strip()
    if not name:
        raise DomainRuleError("A student needs a name.")
    if students.get_by_name(name) is not None:
        raise DomainRuleError(
            f"A student called {name!r} already exists.",
            detail="Names identify students here, so they have to be distinct.",
        )
    row = students.add(name, email=identity.email if identity else str(payload.email).strip())
    if identity is not None:
        row.external_id = identity.external_id
    session.commit()
    logger.info("Enrolled student %s (%s).", row.id, name)
    return StudentIdentityOut.from_row(row)


@router.post("/students/resume", response_model=StudentResumeOut)
def resume_student(
    session: DbSession, payload: ResumeStudentRequest, identity: StudentIdentity = None
) -> StudentResumeOut:
    """Recognise a returning browser by its stored token (ADR-041).

    Public, like enrolment: students have no login. An unknown token is a 404 so
    the caller can drop its stale copy and fall back to enrolling; a known token
    returns the learner, plus their one unfinished run if there is one -- against
    *any* classroom set, not only this link's, because a student runs a single
    session at a time (see :func:`start_training_session`) and the join screen has
    to be able to send them back to it whichever link they arrive on.
    """
    student = _by_token(session, identity, payload.resume_token)
    if student is None:
        raise NotFoundError("That resume token does not match any learner.")
    # Validates that the classroom link points at a real set, even though the
    # open run below is found without reference to it.
    QuestionSetRepository(session).get(payload.set_version_id)
    open_run = TrainingSessionRepository(session).open_session_for(student.id)
    active = _session_out(session, open_run.id) if open_run is not None else None
    return StudentResumeOut(student=StudentIdentityOut.from_row(student), active_session=active)


@router.get(
    "/students/{student_id}",
    response_model=StudentOut,
    dependencies=[Depends(current_active_user)],
)
def get_student(session: DbSession, course: CourseScope, student_id: int) -> StudentOut:
    row = _student_in_course(session, student_id, course)
    return StudentOut.from_row(
        row, answered_count=StudentAttemptRepository(session).count_answered(student_id)
    )


@router.get(
    "/students/{student_id}/progress",
    response_model=StudentProgressOut,
    dependencies=[Depends(current_active_user)],
)
def student_progress(
    session: DbSession, course: CourseScope, student_id: int
) -> StudentProgressOut:
    """Measured mastery, weakness and history for one learner (instructor view)."""
    _student_in_course(session, student_id, course)
    return _progress(session, student_id)


@router.get("/training-sessions/{training_session_id}/progress", response_model=StudentProgressOut)
def training_session_progress(
    session: DbSession, learner: Learner, training_session_id: int
) -> StudentProgressOut:
    """The learner's own progress, for the student page.

    Keyed by the run, like every other student-page call (``/next``, ``/answer``): the student
    has no instructor login, so ``/students/{id}/progress`` answered 401 and the page's progress
    sidebar never loaded.
    """
    run = _own_run(session, learner, training_session_id)
    return _progress(session, run.student_id)


def _progress(session: DbSession, student_id: int) -> StudentProgressOut:
    """Measured mastery, weakness and history for one learner.

    Only what has been scored appears. State rows are created on first touch
    (ADR-041), so a subtopic nobody has been asked about is absent rather than
    shown at a starting value it was never actually assigned.
    """
    student = StudentRepository(session).get(student_id)
    state = StudentStateRepository(session)
    attempts = StudentAttemptRepository(session)
    curriculum = CurriculumRepository(session)

    mastery_rows = state.list_mastery(student_id)
    weakness_rows = state.list_weakness(student_id)
    topic_names = curriculum.topic_names_for([row.topic_id for row in mastery_rows])
    subtopic_labels = curriculum.subtopic_labels_for([row.subtopic_id for row in weakness_rows])

    history = attempts.list_for_student(student_id, limit=RECENT_ATTEMPTS)
    scored = [attempt.score for attempt in history if attempt.score is not None]

    return StudentProgressOut(
        student=StudentOut.from_row(student, answered_count=attempts.count_answered(student_id)),
        answered=attempts.count_answered(student_id),
        average_score=sum(scored) / len(scored) if scored else None,
        topics=[
            TopicMasteryOut(
                topic_id=row.topic_id,
                # A topic deleted from the curriculum leaves its measurement
                # behind. Naming it honestly beats hiding a real observation.
                topic_name=topic_names.get(row.topic_id, f"Topic {row.topic_id} (removed)"),
                p_known=row.p_known,
                band=mastery_band(row.p_known),
                next_difficulty=difficulty_for_mastery(row.p_known),
                observations=row.observations,
            )
            for row in mastery_rows
        ],
        subtopics=[
            SubtopicWeaknessOut(
                subtopic_id=row.subtopic_id,
                subtopic_name=subtopic_labels.get(row.subtopic_id, (None, None))[0]
                or f"Subtopic {row.subtopic_id} (removed)",
                topic_name=subtopic_labels.get(row.subtopic_id, (None, None))[1] or "—",
                weakness=row.weakness,
                observations=row.observations,
            )
            for row in weakness_rows
        ],
        recent_attempts=[AttemptOut.from_row(row) for row in history],
        sessions=[
            TrainingSessionOut.from_row(row, student_name=student.display_name)
            for row in TrainingSessionRepository(session).list_for_student(student_id)
        ],
    )


@router.post(
    "/training-sessions", response_model=TrainingSessionOut, status_code=status.HTTP_201_CREATED
)
def start_training_session(
    session: DbSession, learner: Learner, payload: StartTrainingSessionRequest
) -> TrainingSessionOut:
    """Begin a run for one student against one frozen question set (ADR-036).

    The seed is generated here and stored, which is what makes the run
    replayable: every roulette draw derives from it and the question's position.

    A learner may hold only one unfinished session at a time. A second is
    refused with :class:`ActiveSessionExistsError` rather than created, because
    two attempt streams folding scores into the same per-student BKT state
    corrupt the mastery estimate (ADR-041) -- and an accidental double-join (a
    second tab, a re-followed link) is a routine event, not an edge case. The
    client recovers by resuming the session the error names.

    Only the learner holding the token may start a run, and only for themselves (ADR-060).
    """
    if learner is None or learner.id != payload.student_id:
        raise NotFoundError(f"Student {payload.student_id} was not found.")
    student = learner
    frozen = QuestionSetRepository(session).get(payload.set_version_id)
    open_run = TrainingSessionRepository(session).open_session_for(student.id)
    if open_run is not None:
        raise ActiveSessionExistsError(
            f"{student.display_name} already has a training session in progress.",
            detail=(
                f"Session {open_run.id} is still open. Finish or leave it before starting "
                "another -- one learner runs one session at a time so a second tab cannot "
                "corrupt the mastery estimate."
            ),
        )
    focus = (
        _focus_topic(session, frozen, payload.focus_topic_id)
        if payload.focus_topic_id is not None
        else None
    )
    row = TrainingSessionRepository(session).create(
        student_id=student.id,
        set_version_id=frozen.id,
        # Bounded to stay comfortably inside a SQLite INTEGER, and only ever used
        # to seed selection -- nothing here is a security decision.
        rng_seed=secrets.randbelow(2**31),
        focus_topic_id=focus.id if focus else None,
        question_limit=FOCUS_QUESTION_LIMIT if focus else None,
    )
    session.commit()
    logger.info(
        "Started training session %s for student %s on set %s.", row.id, student.id, frozen.id
    )
    return TrainingSessionOut.from_row(
        row,
        student_name=student.display_name,
        set_label=frozen.label,
        focus_topic_name=focus.name if focus else None,
    )


@router.get(
    "/training-sessions",
    response_model=TrainingSessionListResponse,
    dependencies=[Depends(current_active_user)],
)
def list_training_sessions(
    session: DbSession, course: CourseScope, student_id: int
) -> TrainingSessionListResponse:
    student = _student_in_course(session, student_id, course)
    rows = TrainingSessionRepository(session).list_for_student(student_id)
    return TrainingSessionListResponse(
        sessions=[
            TrainingSessionOut.from_row(row, student_name=student.display_name) for row in rows
        ],
        total=len(rows),
    )


@router.get("/training-sessions/{training_session_id}", response_model=TrainingSessionOut)
def get_training_session(
    session: DbSession, learner: Learner, training_session_id: int
) -> TrainingSessionOut:
    _own_run(session, learner, training_session_id)
    return _session_out(session, training_session_id)


@router.get("/training-sessions/{training_session_id}/next", response_model=ServedQuestionOut)
def next_question(
    session: DbSession,
    learner: Learner,
    training_session_id: int,
    background_tasks: BackgroundTasks,
    request: Request = None,  # type: ignore[assignment]  # None only when called directly
    queue: JobQueueDep = None,  # type: ignore[assignment]
) -> ServedQuestionOut | JSONResponse:
    """Serve the next question.

    Not idempotent in the HTTP sense -- it writes an attempt row and lowers the
    served question's priority -- but it *is* idempotent while a question is
    outstanding: asking again returns the same one rather than drawing another.
    A GET is still the honest verb, because what a client wants here is the
    session's current question.

    When the bank has nothing new for this student, a question is generated live
    (:mod:`app.generation.live`) and this answers ``question_generating`` until it is ready;
    the client keeps polling.
    """
    _own_run(session, learner, training_session_id)
    return _next_or_generate(
        session, training_session_id, background_tasks, _live(request, queue), force=False
    )


@router.post(
    "/training-sessions/{training_session_id}/live-question", response_model=ServedQuestionOut
)
def request_live_question(
    session: DbSession,
    learner: Learner,
    training_session_id: int,
    background_tasks: BackgroundTasks,
    request: Request = None,  # type: ignore[assignment]  # None only when called directly
    queue: JobQueueDep = None,  # type: ignore[assignment]
) -> ServedQuestionOut | JSONResponse:
    """``/next``, but generate even right after a failed attempt: the student asked to retry."""
    _own_run(session, learner, training_session_id)
    return _next_or_generate(
        session, training_session_id, background_tasks, _live(request, queue), force=True
    )


def _error_response(exc: AdaptiveTrainerError, background_tasks: BackgroundTasks) -> JSONResponse:
    # Raising would discard the injected BackgroundTasks. Return the same
    # error contract explicitly so depletion still schedules replenishment.
    error = {"code": exc.code, "message": exc.message}
    if exc.detail is not None:
        error["detail"] = exc.detail
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": error},
        background=background_tasks,
    )


def _live(request: Request | None, queue: JobQueue | None) -> LiveQueue | None:
    """Where a missing tutorial block's job goes (``app/tutorials/live.py``); ``None`` (write
    nothing) when the route is called directly, as some tests do."""
    if request is None or queue is None:
        return None
    from app.web.routes.api.retrieval import get_query_embedder
    from app.web.routes.api.tutorials import get_tutorial_client

    overrides = request.app.dependency_overrides
    return LiveQueue(
        queue,
        # Test overrides only; in production the job builds both when it runs.
        client=overrides[get_tutorial_client]() if get_tutorial_client in overrides else None,
        embedder=overrides[get_query_embedder]() if get_query_embedder in overrides else None,
    )


def _next_or_generate(
    session: DbSession,
    training_session_id: int,
    background_tasks: BackgroundTasks,
    live: LiveQueue | None,
    *,
    force: bool,
) -> ServedQuestionOut | JSONResponse:
    try:
        result = next_for_session(session, training_session_id, force=force)
    except FocusCompletedError as exc:
        # The engine ended the run; keep that, then tell the client the practice is done.
        session.commit()
        return _error_response(exc, background_tasks)
    except NoQuestionAvailableError as exc:
        if plan_refill(session, training_session_id) is not None:
            background_tasks.add_task(schedule_refill, training_session_id)
        session.commit()
        return _error_response(exc, background_tasks)
    if isinstance(result, LiveQuestionJobRow):
        if RoundStatus(result.status) is RoundStatus.QUEUED:
            background_tasks.add_task(run_live_job, result.id)
        session.commit()
        return _error_response(
            QuestionGeneratingError(
                "Generating a new question for you.",
                detail=(
                    "You have answered everything available at this point, so a question is "
                    "being written for you now. This usually takes under a minute."
                ),
            ),
            background_tasks,
        )
    served = result
    if plan_refill(session, training_session_id) is not None:
        background_tasks.add_task(schedule_refill, training_session_id)
    # Composed before the commit: showing them is logged for per-recipe stats (Task 28).
    preteach = preteach_blocks(session, served.attempt, live=live)
    session.commit()
    subtopic_name = None
    if served.attempt.subtopic_id is not None:
        labels = CurriculumRepository(session).subtopic_labels_for([served.attempt.subtopic_id])
        subtopic_name = labels.get(served.attempt.subtopic_id, (None, None))[0]
    out = ServedQuestionOut.from_served(served, subtopic_name=subtopic_name)
    out.preteach_blocks = [StudentTutorialBlockOut.model_validate(block) for block in preteach]
    return out


@router.post(
    "/attempts/{attempt_id}/answer",
    response_model=AnsweredOut,
    dependencies=[Depends(limit_code_runs)],
)
def answer_attempt(
    session: DbSession,
    learner: Learner,
    attempt_id: int,
    payload: AnswerRequest,
    request: Request = None,  # type: ignore[assignment]  # None only when called directly
    queue: JobQueueDep = None,  # type: ignore[assignment]
) -> AnsweredOut:
    """Score a submitted answer and fold it into the student's state."""
    _own_attempt(session, learner, attempt_id)
    try:
        result = AdaptiveTrainingEngine(session).submit_answer(attempt_id, payload.answer)
    except Exception:
        session.rollback()
        raise
    blocks = blocks_after_answer(
        session, result.attempt, mastery=result.mastery_after, live=_live(request, queue)
    )
    session.commit()
    if queue is not None and result.attempt.session_id is not None:
        # Write the next question while the student reads this result.
        queue.submit(prefetch_next, result.attempt.session_id)
    out = AnsweredOut.from_result(result)
    out.tutorial_blocks = [StudentTutorialBlockOut.model_validate(block) for block in blocks]
    return out


@router.post(
    "/attempts/{attempt_id}/run",
    response_model=RunCodeOut,
    dependencies=[Depends(limit_code_runs)],
)
def run_attempt_code(
    session: DbSession, learner: Learner, attempt_id: int, payload: RunCodeRequest
) -> RunCodeOut:
    """Run the student's program for an open Python code question; nothing is scored."""
    attempt = _own_attempt(session, learner, attempt_id)
    if attempt.score is not None:
        raise DomainRuleError("This question has already been answered.")
    question = QuestionRepository(session).get(attempt.question_id)
    view = student_payload(
        blueprint_id=question.blueprint_id,
        question_type=question.question_type,
        content=question.content,
        seed=attempt.id,
    )
    return run_student_code(view, payload.code, payload.stdin)


@router.get("/attempts/{attempt_id}", response_model=AttemptOut)
def get_attempt(session: DbSession, learner: Learner, attempt_id: int) -> AttemptOut:
    return AttemptOut.from_row(_own_attempt(session, learner, attempt_id))


@router.get("/attempts/{attempt_id}/review", response_model=QuestionDetail)
def review_attempt(session: DbSession, learner: Learner, attempt_id: int) -> QuestionDetail:
    """The answered question with its answer key, for the student's result card.

    Only once *this* attempt has been answered: before that the key would answer the question
    being asked. The student page used the instructor-only ``/questions/{id}`` and never got past
    "Loading the correct answer".
    """
    attempt = _own_attempt(session, learner, attempt_id)
    if attempt.score is None:
        raise DomainRuleError(
            "Answer the question first.",
            detail=f"Attempt {attempt_id} has not been answered, so its answer key is not shown.",
        )
    from app.web.routes.api.questions import get_question

    # Attempt ownership pins the reviewed question; the student page carries no
    # instructor course filter. Use the explicit scope added by the course API.
    detail = get_question(session, course=None, question_id=attempt.question_id)
    # The program and the other copies' keys are the professor's (ADR-080).
    detail = detail.model_copy(update={"figure_copies": [], "figure_program": None})
    variant = attempt_variant(session, attempt)
    if variant is None:
        return detail
    # A computed-figure question (ADR-080): show the copy this student answered, with its own
    # key. The checks, attempts and judge notes describe a different copy, so they are left out.
    from app.question_types import figure_view

    return detail.model_copy(
        update={
            "question": type(detail.question).model_validate(
                {
                    **detail.question.model_dump(),
                    "prompt": variant.prompt,
                    "figure": figure_view(variant.content),
                }
            ),
            "reference_solution": variant.reference_solution,
            "content": variant.content,
            "validation_checks": [],
            "generation_attempts": [],
            "pedagogical_eval": None,
            "pedagogical_error_message": None,
            "custom_results": [],
            "judge_trust": None,
            "personalization": None,
            "original_prompt": None,
            "original_reference_solution": None,
            "original_tests": None,
            "reviews": [],
            "borderline_notes": [],
        }
    )


@router.post("/training-sessions/{training_session_id}/end", response_model=TrainingSessionOut)
def end_training_session(
    session: DbSession, learner: Learner, training_session_id: int
) -> TrainingSessionOut:
    repository = TrainingSessionRepository(session)
    repository.end(_own_run(session, learner, training_session_id))
    session.commit()
    return _session_out(session, training_session_id)


def _session_out(session: DbSession, training_session_id: int) -> TrainingSessionOut:
    row = TrainingSessionRepository(session).get(training_session_id)
    student = StudentRepository(session).get(row.student_id)
    label = None
    if row.set_version_id is not None:
        label = QuestionSetRepository(session).get(row.set_version_id).label
    focus = session.get(TopicRow, row.focus_topic_id) if row.focus_topic_id else None
    return TrainingSessionOut.from_row(
        row,
        student_name=student.display_name,
        set_label=label,
        focus_topic_name=focus.name if focus else None,
    )

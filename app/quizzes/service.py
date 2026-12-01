"""Static quizzes (ADR-084): one service function per operation, used by routes and the agent.

A quiz belongs to one course and one approved syllabus. Its questions are written once (by the
course assistant, or by hand on the Quizzes page) and every student gets the same questions in
the same order with the same feedback; nothing here selects, generates or tutors.

``course`` is the request's course scope. It is ``None`` only in unscoped test calls, where the
quiz takes its course from the syllabus.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import replace
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.assessment.blueprints import is_retired
from app.assessment.catalog import course_question_types, retired_types
from app.assessment.run import RunCodeOut, run_student_code
from app.assessment.serving import student_payload
from app.domain.enums import CurriculumStatus, Difficulty, QuestionType
from app.errors import DomainRuleError, NotFoundError
from app.persistence.models import CourseRow, CurriculumVersionRow, QuizQuestionRow, QuizRow
from app.persistence.repositories import CurriculumRepository

from .questions import PreparedQuestion, mark, prepare, student_question
from .schemas import (
    QuizAnswerOut,
    QuizDetailOut,
    QuizQuestionIn,
    QuizQuestionOut,
    QuizQuestionUpdate,
    QuizSubtopicOut,
    QuizSummaryOut,
    QuizTopicOut,
    StudentQuizCardOut,
    StudentQuizListOut,
    StudentQuizOut,
    StudentTopicQuizOut,
)

DRAFT = "draft"
PUBLISHED = "published"


# -- Loading and checks -------------------------------------------------------------------


def _version(session: Session, version_id: int, course: int | None) -> CurriculumVersionRow:
    version = CurriculumRepository(session).get_with_tree(version_id)
    if course is not None and version.course_id != course:
        raise NotFoundError(f"Curriculum version {version_id} does not exist.")
    return version


def _subtopic_ids(version: CurriculumVersionRow) -> set[int]:
    return {sub.id for topic in version.topics for sub in topic.subtopics}


def _load(session: Session, quiz_id: int) -> QuizRow | None:
    return session.scalars(
        select(QuizRow).options(selectinload(QuizRow.questions)).where(QuizRow.id == quiz_id)
    ).first()


def _quiz(session: Session, quiz_id: int, course: int | None) -> QuizRow:
    quiz = _load(session, quiz_id)
    if quiz is None or (course is not None and quiz.course_id != course):
        raise NotFoundError(f"Quiz {quiz_id} does not exist.")
    return quiz


def _published(session: Session, quiz_id: int) -> QuizRow:
    quiz = _load(session, quiz_id)
    if quiz is None or quiz.status != PUBLISHED:
        raise NotFoundError("This quiz is not available.")
    return quiz


def _prepare_all(
    session: Session,
    quiz_course_id: int,
    version: CurriculumVersionRow,
    questions: list[QuizQuestionIn],
    *,
    shuffle: bool,
    first_number: int = 1,
) -> list[PreparedQuestion]:
    """Validate and check every question against its blueprint (in the course's enabled
    blueprints) or its type (in the course's question types)."""
    topic_of = {sub.id: topic.id for topic in version.topics for sub in topic.subtopics}
    unknown = sorted({q.subtopic_id for q in questions} - topic_of.keys())
    if unknown:
        raise DomainRuleError(
            "A question names a subtopic that is not in this quiz's syllabus.",
            detail=f"Unknown subtopic ids: {', '.join(map(str, unknown))}.",
        )
    course = session.get(CourseRow, quiz_course_id)
    allowed = list(course_question_types(course.subject, course.question_types)) if course else None
    blueprints = (
        [bp for bp in course.allowed_blueprints if not is_retired(bp)]
        if course and course.allowed_blueprints
        else None
    )
    return [
        replace(
            prepare(
                item,
                topic_id=topic_of[item.subtopic_id],
                allowed_types=allowed,
                number=first_number + offset,
                shuffle=shuffle,
                allowed_blueprints=blueprints,
            ),
            difficulty=item.difficulty.value if item.difficulty else None,
        )
        for offset, item in enumerate(questions)
    ]


def _store(row: QuizQuestionRow, prepared: PreparedQuestion) -> None:
    row.subtopic_id = prepared.subtopic_id
    row.question_type = prepared.question_type.value
    row.blueprint_id = prepared.blueprint_id
    row.prompt = prepared.prompt
    row.content = prepared.content
    row.tests = prepared.tests
    row.explanation = prepared.explanation
    row.difficulty = prepared.difficulty


def _append(quiz: QuizRow, questions: list[PreparedQuestion]) -> None:
    next_position = Counter[int]()
    for existing in quiz.questions:
        next_position[existing.subtopic_id] = max(
            next_position[existing.subtopic_id], existing.position + 1
        )
    for prepared in questions:
        row = QuizQuestionRow(position=next_position[prepared.subtopic_id])
        _store(row, prepared)
        quiz.questions.append(row)
        next_position[prepared.subtopic_id] += 1


def _ordered(quiz: QuizRow, live: set[int]) -> list[QuizQuestionRow]:
    """The quiz's questions on subtopics still in the syllabus, in their subtopic order."""
    return sorted(
        (q for q in quiz.questions if q.subtopic_id in live), key=lambda q: (q.position, q.id)
    )


def _served(questions: Iterable[QuizQuestionRow]) -> list[QuizQuestionRow]:
    """What students see: a retired type (ADR-087) stays in the quiz but is never served."""
    retired = retired_types()
    return [q for q in questions if q.question_type not in retired]


def _touch(quiz: QuizRow) -> None:
    quiz.updated_at = datetime.now(UTC)


# -- Views ----------------------------------------------------------------------------------


def _levelled(questions: Iterable[QuizQuestionRow]) -> bool:
    """A quiz is levelled (ADR-093) when its questions carry difficulties."""
    return any(q.difficulty for q in questions)


def _level_counts(questions: list[QuizQuestionRow]) -> dict[int, dict[Difficulty, int]]:
    counts: dict[int, dict[Difficulty, int]] = {}
    for q in questions:
        if q.difficulty:
            level = Difficulty(q.difficulty)
            per = counts.setdefault(q.subtopic_id, {})
            per[level] = per.get(level, 0) + 1
    return counts


def _slots(questions: list[QuizQuestionRow]) -> list[dict[Difficulty, int]]:
    """One subtopic's questions as slots: slot ``k`` holds the ``k``-th question of each level.

    A student who picks a level answers every slot holding that level, and can switch any one
    slot to another level it holds. Each question sits in exactly one slot, so no level choice
    repeats a question. Unlevelled questions are each their own medium slot.
    """
    by_level: dict[Difficulty, list[QuizQuestionRow]] = {level: [] for level in Difficulty}
    for q in questions:
        by_level[Difficulty(q.difficulty) if q.difficulty else Difficulty.MEDIUM].append(q)
    depth = max((len(qs) for qs in by_level.values()), default=0)
    return [
        {level: qs[k].id for level, qs in by_level.items() if k < len(qs)} for k in range(depth)
    ]


def _tree(
    version: CurriculumVersionRow, quiz: QuizRow, *, students: bool = False
) -> list[QuizTopicOut]:
    questions = _served(quiz.questions) if students else quiz.questions
    counts = Counter(q.subtopic_id for q in questions)
    levels = _level_counts(list(questions))
    return [
        QuizTopicOut(
            id=topic.id,
            name=topic.name,
            description=topic.description,
            question_count=sum(counts[sub.id] for sub in topic.subtopics),
            subtopics=[
                QuizSubtopicOut(
                    id=sub.id,
                    name=sub.name,
                    description=sub.description,
                    question_count=counts[sub.id],
                    difficulty_counts=levels.get(sub.id, {}),
                )
                for sub in topic.subtopics
            ],
        )
        for topic in version.topics
    ]


def _summary(quiz: QuizRow, version: CurriculumVersionRow) -> QuizSummaryOut:
    questions = _ordered(quiz, _subtopic_ids(version))
    return QuizSummaryOut(
        id=quiz.id,
        title=quiz.title,
        description=quiz.description,
        status=PUBLISHED if quiz.status == PUBLISHED else DRAFT,
        curriculum_version_id=quiz.curriculum_version_id,
        curriculum_label=version.label,
        question_count=len(questions),
        subtopic_count=len({q.subtopic_id for q in questions}),
        created_at=quiz.created_at,
        updated_at=quiz.updated_at,
        published_at=quiz.published_at,
    )


def _question_out(row: QuizQuestionRow) -> QuizQuestionOut:
    return QuizQuestionOut(
        id=row.id,
        subtopic_id=row.subtopic_id,
        position=row.position,
        question_type=row.question_type,
        blueprint_id=row.blueprint_id,
        prompt=row.prompt,
        content=row.content or {},
        explanation=row.explanation,
        difficulty=row.difficulty,
    )


def quiz_detail(session: Session, course: int | None, quiz_id: int) -> QuizDetailOut:
    quiz = _quiz(session, quiz_id, course)
    version = _version(session, quiz.curriculum_version_id, None)
    return QuizDetailOut(
        **_summary(quiz, version).model_dump(),
        topics=_tree(version, quiz),
        questions=[_question_out(q) for q in _ordered(quiz, _subtopic_ids(version))],
    )


def list_quizzes(session: Session, course: int | None) -> list[QuizSummaryOut]:
    stmt = select(QuizRow).options(selectinload(QuizRow.questions)).order_by(QuizRow.id.desc())
    if course is not None:
        stmt = stmt.where(QuizRow.course_id == course)
    return [
        _summary(quiz, _version(session, quiz.curriculum_version_id, None))
        for quiz in session.scalars(stmt).all()
    ]


# -- Professor writes ------------------------------------------------------------------------


def create_quiz(
    session: Session,
    course: int | None,
    *,
    curriculum_version_id: int,
    title: str,
    description: str | None = None,
    questions: list[QuizQuestionIn] | None = None,
    shuffle: bool = False,
) -> QuizDetailOut:
    """Save a draft quiz over an approved syllabus, with any questions given.

    ``shuffle`` reorders multiple-choice options (the assistant's questions; see ``prepare``).
    """
    version = _version(session, curriculum_version_id, course)
    if version.status != CurriculumStatus.APPROVED:
        raise DomainRuleError("A quiz can only be built on an approved syllabus.")
    if version.course_id is None:
        raise DomainRuleError("This syllabus belongs to no course.")
    title = title.strip()
    if not title:
        raise DomainRuleError("A quiz needs a title.")
    prepared = _prepare_all(session, version.course_id, version, questions or [], shuffle=shuffle)
    quiz = QuizRow(
        course_id=version.course_id,
        curriculum_version_id=version.id,
        title=title,
        description=(description or "").strip() or None,
        status=DRAFT,
    )
    session.add(quiz)
    _append(quiz, prepared)
    session.commit()
    return quiz_detail(session, course, quiz.id)


def add_questions(
    session: Session,
    course: int | None,
    quiz_id: int,
    questions: list[QuizQuestionIn],
    *,
    shuffle: bool = False,
) -> QuizDetailOut:
    """Append questions to a quiz; each goes last in its subtopic."""
    quiz = _quiz(session, quiz_id, course)
    version = _version(session, quiz.curriculum_version_id, None)
    prepared = _prepare_all(
        session,
        quiz.course_id,
        version,
        questions,
        shuffle=shuffle,
        first_number=len(quiz.questions) + 1,
    )
    _append(quiz, prepared)
    _touch(quiz)
    session.commit()
    return quiz_detail(session, course, quiz_id)


def update_quiz(
    session: Session,
    course: int | None,
    quiz_id: int,
    *,
    title: str | None = None,
    description: str | None = None,
    fields_set: set[str] | None = None,
) -> QuizDetailOut:
    """Rename a quiz or change its description; ``fields_set`` says which were sent."""
    quiz = _quiz(session, quiz_id, course)
    fields_set = fields_set if fields_set is not None else {"title", "description"}
    if "title" in fields_set and title is not None:
        if not title.strip():
            raise DomainRuleError("A quiz needs a title.")
        quiz.title = title.strip()
    if "description" in fields_set:
        quiz.description = (description or "").strip() or None
    _touch(quiz)
    session.commit()
    return quiz_detail(session, course, quiz_id)


def update_question(
    session: Session, course: int | None, quiz_id: int, question_id: int, body: QuizQuestionUpdate
) -> QuizDetailOut:
    quiz = _quiz(session, quiz_id, course)
    row = next((q for q in quiz.questions if q.id == question_id), None)
    if row is None:
        raise NotFoundError(f"Question {question_id} is not in this quiz.")
    version = _version(session, quiz.curriculum_version_id, None)
    number = 1 + next(i for i, q in enumerate(_ordered(quiz, _subtopic_ids(version))) if q is row)
    (prepared,) = _prepare_all(
        session, quiz.course_id, version, [body], shuffle=False, first_number=number
    )
    if prepared.subtopic_id != row.subtopic_id:
        row.position = 1 + max(
            (q.position for q in quiz.questions if q.subtopic_id == prepared.subtopic_id),
            default=-1,
        )
    _store(row, prepared)
    _touch(quiz)
    session.commit()
    return quiz_detail(session, course, quiz_id)


def delete_question(
    session: Session, course: int | None, quiz_id: int, question_id: int
) -> QuizDetailOut:
    quiz = _quiz(session, quiz_id, course)
    row = next((q for q in quiz.questions if q.id == question_id), None)
    if row is None:
        raise NotFoundError(f"Question {question_id} is not in this quiz.")
    quiz.questions.remove(row)
    _touch(quiz)
    session.commit()
    return quiz_detail(session, course, quiz_id)


def set_published(
    session: Session, course: int | None, quiz_id: int, published: bool
) -> QuizDetailOut:
    """Put a quiz on the course's student quiz link, or take it off. Needs one question."""
    quiz = _quiz(session, quiz_id, course)
    if published:
        live = _subtopic_ids(_version(session, quiz.curriculum_version_id, None))
        if not _ordered(quiz, live):
            raise DomainRuleError("A quiz needs at least one question before it is published.")
        quiz.status = PUBLISHED
        quiz.published_at = datetime.now(UTC)
    else:
        quiz.status = DRAFT
    session.commit()
    return quiz_detail(session, course, quiz_id)


def delete_quiz(session: Session, course: int | None, quiz_id: int) -> None:
    session.delete(_quiz(session, quiz_id, course))
    session.commit()


# -- Student reads (public, by link) --------------------------------------------------------


def student_quiz_list(session: Session, course_id: int) -> StudentQuizListOut:
    """The published quizzes of a course, for its student quiz link."""
    course = session.get(CourseRow, course_id)
    if course is None:
        raise NotFoundError("This course does not exist.")
    quizzes = session.scalars(
        select(QuizRow)
        .options(selectinload(QuizRow.questions))
        .where(QuizRow.course_id == course_id, QuizRow.status == PUBLISHED)
        .order_by(QuizRow.published_at, QuizRow.id)
    ).all()
    cards = []
    for quiz in quizzes:
        version = _version(session, quiz.curriculum_version_id, None)
        cards.append(
            StudentQuizCardOut(
                id=quiz.id,
                title=quiz.title,
                description=quiz.description,
                question_count=len(_served(_ordered(quiz, _subtopic_ids(version)))),
                topic_count=len(version.topics),
            )
        )
    return StudentQuizListOut(course_name=course.name, quizzes=cards)


def student_quiz(session: Session, quiz_id: int) -> StudentQuizOut:
    """A published quiz's topics and subtopics with question counts; no questions."""
    quiz = _published(session, quiz_id)
    version = _version(session, quiz.curriculum_version_id, None)
    course = session.get(CourseRow, quiz.course_id)
    return StudentQuizOut(
        id=quiz.id,
        title=quiz.title,
        description=quiz.description,
        course_id=quiz.course_id,
        course_name=course.name if course else "",
        question_count=len(_served(_ordered(quiz, _subtopic_ids(version)))),
        topics=_tree(version, quiz, students=True),
        levelled=_levelled(_served(quiz.questions)),
    )


def student_topic(session: Session, quiz_id: int, topic_id: int) -> StudentTopicQuizOut:
    """One topic's questions, every subtopic's in syllabus order, without the answer key."""
    quiz = _published(session, quiz_id)
    version = _version(session, quiz.curriculum_version_id, None)
    topic = next((t for t in version.topics if t.id == topic_id), None)
    if topic is None:
        raise NotFoundError("This topic is not in the quiz.")
    per_subtopic = [_served(_ordered(quiz, {sub.id})) for sub in topic.subtopics]
    levelled = _levelled(q for qs in per_subtopic for q in qs)
    return StudentTopicQuizOut(
        quiz_id=quiz.id,
        quiz_title=quiz.title,
        topic_id=topic.id,
        topic_name=topic.name,
        questions=[student_question(q) for qs in per_subtopic for q in qs],
        slots=[slot for qs in per_subtopic for slot in _slots(qs)] if levelled else [],
    )


def check_answer(session: Session, quiz_id: int, question_id: int, answer: str) -> QuizAnswerOut:
    """Mark one answer with the type's grader. Stateless: the same answer gets the same mark."""
    quiz = _published(session, quiz_id)
    row = next((q for q in _served(quiz.questions) if q.id == question_id), None)
    if row is None:
        raise NotFoundError("This question is not in the quiz.")
    return mark(row, answer)


def run_code(
    session: Session, quiz_id: int, question_id: int, code: str, stdin: str = ""
) -> RunCodeOut:
    """Run the student's program for one Python code question and return its output.

    Nothing is graded or stored; "Check answer" still marks the submission.
    """
    quiz = _published(session, quiz_id)
    row = next((q for q in _served(quiz.questions) if q.id == question_id), None)
    if row is None:
        raise NotFoundError("This question is not in the quiz.")
    view = student_payload(
        blueprint_id=row.blueprint_id,
        question_type=QuestionType(row.question_type),
        content=row.content,
        seed=row.id,
    )
    return run_student_code(view, code, stdin)

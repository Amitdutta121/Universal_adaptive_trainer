"""Static quizzes (ADR-084): the professor's Quizzes page and the student quiz link.

``router`` is professor-only (mounted behind ``current_active_user``). ``student_router`` is the
anonymous quiz link: a course's published quizzes, one quiz's syllabus, a subtopic's questions
without the answer key, and marking one answer. It reads published quizzes only.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Cookie, Response, status

from app.assessment.run import RunCodeOut, RunCodeRequest
from app.persistence.models import QuizQuestionRow, QuizRow
from app.quizzes import service
from app.quizzes.schemas import (
    AddQuizQuestionsRequest,
    CreateQuizRequest,
    QuizAnswerOut,
    QuizAnswerRequest,
    QuizDetailOut,
    QuizListOut,
    QuizQuestionUpdate,
    StudentQuizListOut,
    StudentQuizOut,
    StudentTopicQuizOut,
    UpdateQuizRequest,
)
from app.study import accounts as study_accounts
from app.study import data as study_data
from app.web.routes.api.deps import CourseScope, DbSession

router = APIRouter(prefix="/quizzes", tags=["quizzes"])
student_router = APIRouter(prefix="/student-quizzes", tags=["student-quizzes"])


@router.get("", response_model=QuizListOut)
def list_quizzes(session: DbSession, course: CourseScope) -> QuizListOut:
    return QuizListOut(quizzes=service.list_quizzes(session, course))


@router.post("", response_model=QuizDetailOut, status_code=status.HTTP_201_CREATED)
def create_quiz(session: DbSession, course: CourseScope, body: CreateQuizRequest) -> QuizDetailOut:
    return service.create_quiz(
        session,
        course,
        curriculum_version_id=body.curriculum_version_id,
        title=body.title,
        description=body.description,
        questions=body.questions,
    )


@router.get("/{quiz_id}", response_model=QuizDetailOut)
def get_quiz(session: DbSession, course: CourseScope, quiz_id: int) -> QuizDetailOut:
    return service.quiz_detail(session, course, quiz_id)


@router.patch("/{quiz_id}", response_model=QuizDetailOut)
def update_quiz(
    session: DbSession, course: CourseScope, quiz_id: int, body: UpdateQuizRequest
) -> QuizDetailOut:
    return service.update_quiz(
        session,
        course,
        quiz_id,
        title=body.title,
        description=body.description,
        fields_set=set(body.model_fields_set),
    )


@router.delete("/{quiz_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_quiz(session: DbSession, course: CourseScope, quiz_id: int) -> Response:
    service.delete_quiz(session, course, quiz_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{quiz_id}/publish", response_model=QuizDetailOut)
def publish_quiz(session: DbSession, course: CourseScope, quiz_id: int) -> QuizDetailOut:
    return service.set_published(session, course, quiz_id, True)


@router.post("/{quiz_id}/unpublish", response_model=QuizDetailOut)
def unpublish_quiz(session: DbSession, course: CourseScope, quiz_id: int) -> QuizDetailOut:
    return service.set_published(session, course, quiz_id, False)


@router.post("/{quiz_id}/questions", response_model=QuizDetailOut)
def add_questions(
    session: DbSession, course: CourseScope, quiz_id: int, body: AddQuizQuestionsRequest
) -> QuizDetailOut:
    return service.add_questions(session, course, quiz_id, body.questions)


@router.put("/{quiz_id}/questions/{quiz_question_id}", response_model=QuizDetailOut)
def update_question(
    session: DbSession,
    course: CourseScope,
    quiz_id: int,
    quiz_question_id: int,
    body: QuizQuestionUpdate,
) -> QuizDetailOut:
    return service.update_question(session, course, quiz_id, quiz_question_id, body)


@router.delete("/{quiz_id}/questions/{quiz_question_id}", response_model=QuizDetailOut)
def delete_question(
    session: DbSession, course: CourseScope, quiz_id: int, quiz_question_id: int
) -> QuizDetailOut:
    return service.delete_question(session, course, quiz_id, quiz_question_id)


# -- Student quiz link (anonymous) ----------------------------------------------------------


@student_router.get("/courses/{course_id}", response_model=StudentQuizListOut)
def student_quiz_list(session: DbSession, course_id: int) -> StudentQuizListOut:
    return service.student_quiz_list(session, course_id)


@student_router.get("/{quiz_id}", response_model=StudentQuizOut)
def student_quiz(session: DbSession, quiz_id: int) -> StudentQuizOut:
    return service.student_quiz(session, quiz_id)


@student_router.get("/{quiz_id}/topics/{topic_id}", response_model=StudentTopicQuizOut)
def student_topic(session: DbSession, quiz_id: int, topic_id: int) -> StudentTopicQuizOut:
    return service.student_topic(session, quiz_id, topic_id)


@student_router.post("/{quiz_id}/questions/{quiz_question_id}/answer", response_model=QuizAnswerOut)
def answer_question(
    session: DbSession,
    quiz_id: int,
    quiz_question_id: int,
    body: QuizAnswerRequest,
    atstudy: Annotated[str | None, Cookie()] = None,
) -> QuizAnswerOut:
    """Mark one answer. A study quiz's answer is also recorded for the participant (ADR-091)."""
    participant = None
    if body.study_phase is not None:
        quiz = session.get(QuizRow, quiz_id)
        if quiz is not None:
            # Refused before marking: a study answer must never go unrecorded.
            participant = study_accounts.logged_in(session, quiz.course_id, atstudy)
    if participant is not None:
        recorded = study_data.recorded_response(session, participant, quiz_question_id)
        if recorded is not None:
            # Each study question is answered once: the first answer stands.
            first = service.check_answer(session, quiz_id, quiz_question_id, recorded.answer)
            return first.model_copy(
                update={"already_answered": True, "recorded_answer": recorded.answer}
            )
    mark = service.check_answer(session, quiz_id, quiz_question_id, body.answer)
    if participant is not None and body.study_phase is not None:
        question = session.get(QuizQuestionRow, quiz_question_id)
        if question is not None:
            study_data.record_response(
                session,
                participant,
                body.study_phase,
                question,
                body.answer,
                mark,
                seconds_on_question=body.seconds_on_question,
            )
            session.commit()
    return mark


@student_router.post("/{quiz_id}/questions/{quiz_question_id}/run", response_model=RunCodeOut)
def run_question_code(
    session: DbSession, quiz_id: int, quiz_question_id: int, body: RunCodeRequest
) -> RunCodeOut:
    return service.run_code(session, quiz_id, quiz_question_id, body.code, body.stdin)

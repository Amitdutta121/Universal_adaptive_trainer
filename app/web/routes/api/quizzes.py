"""Static quizzes (ADR-084): the professor's Quizzes page and the student quiz link.

``router`` is professor-only (mounted behind ``current_active_user``). ``student_router`` is the
quiz link: a course's published quizzes, one quiz's syllabus, a subtopic's questions without the
answer key, and marking one answer. It reads published quizzes only. It is anonymous in password
mode and needs the gateway identity in header mode; a learning-study quiz's questions are only
for a participant who has reached that step (ADR-106).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.assessment.run import RunCodeOut, RunCodeRequest
from app.persistence.models import QuizQuestionRow, QuizRow, StudyParticipantRow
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
from app.study import data as study_data
from app.study.quizzes import UNMARKED_PHASES, phase_of, require_step_open
from app.web.routes.api.deps import CourseScope, DbSession
from app.web.routes.api.student_access import limit_code_runs, student_identity
from app.web.routes.api.study import StudyCookie, current_participant

router = APIRouter(prefix="/quizzes", tags=["quizzes"])
student_router = APIRouter(
    prefix="/student-quizzes", tags=["student-quizzes"], dependencies=[Depends(student_identity)]
)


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


# -- Student quiz link ----------------------------------------------------------------------


def _study_access(
    session: DbSession, request: Request, quiz_id: int, atstudy: StudyCookie = None
) -> tuple[StudyParticipantRow, study_data.StudyPhase] | None:
    """The participant and step when the quiz is a study quiz; ``None`` for any other quiz.

    Raises when there is no participant, or they have not reached this step.
    """
    quiz = session.get(QuizRow, quiz_id)
    phase = phase_of(quiz.course_id, quiz_id) if quiz is not None else None
    if quiz is None or phase is None:
        return None
    participant = current_participant(session, request, quiz.course_id, atstudy)
    require_step_open(participant, phase)
    return participant, phase


StudyAccess = Annotated[
    tuple[StudyParticipantRow, study_data.StudyPhase] | None, Depends(_study_access)
]


@student_router.get("/courses/{course_id}", response_model=StudentQuizListOut)
def student_quiz_list(session: DbSession, course_id: int) -> StudentQuizListOut:
    return service.student_quiz_list(session, course_id)


@student_router.get("/{quiz_id}", response_model=StudentQuizOut)
def student_quiz(session: DbSession, quiz_id: int) -> StudentQuizOut:
    return service.student_quiz(session, quiz_id)


@student_router.get("/{quiz_id}/topics/{topic_id}", response_model=StudentTopicQuizOut)
def student_topic(
    session: DbSession, study: StudyAccess, quiz_id: int, topic_id: int
) -> StudentTopicQuizOut:
    return service.student_topic(session, quiz_id, topic_id)


@student_router.post(
    "/{quiz_id}/questions/{quiz_question_id}/answer",
    response_model=QuizAnswerOut,
    dependencies=[Depends(limit_code_runs)],
)
def answer_question(
    session: DbSession,
    study: StudyAccess,
    quiz_id: int,
    quiz_question_id: int,
    body: QuizAnswerRequest,
) -> QuizAnswerOut:
    """Mark one answer. A study quiz's answer is always recorded for the participant (ADR-091);
    on the pre-test and post-test the mark is stored but not shown (ADR-106)."""
    if study is not None:
        participant, phase = study
        recorded = study_data.recorded_response(session, participant, quiz_question_id)
        if recorded is not None:
            # Each study question is answered once: the first answer stands.
            first = service.check_answer(session, quiz_id, quiz_question_id, recorded.answer)
            first = first.model_copy(
                update={"already_answered": True, "recorded_answer": recorded.answer}
            )
            return first.withheld() if phase in UNMARKED_PHASES else first
    mark = service.check_answer(session, quiz_id, quiz_question_id, body.answer)
    if study is not None:
        question = session.get(QuizQuestionRow, quiz_question_id)
        if question is not None:
            study_data.record_response(
                session,
                participant,
                phase,
                question,
                body.answer,
                mark,
                seconds_on_question=body.seconds_on_question,
            )
            session.commit()
        if phase in UNMARKED_PHASES:
            return mark.withheld()
    return mark


@student_router.post(
    "/{quiz_id}/questions/{quiz_question_id}/run",
    response_model=RunCodeOut,
    dependencies=[Depends(limit_code_runs)],
)
def run_question_code(
    session: DbSession,
    study: StudyAccess,
    quiz_id: int,
    quiz_question_id: int,
    body: RunCodeRequest,
) -> RunCodeOut:
    return service.run_code(session, quiz_id, quiz_question_id, body.code, body.stdin)

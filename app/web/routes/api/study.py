"""The learning study's participant accounts (ADR-090) and its research exports (ADR-091).

Public routes under ``/api/study/{course_id}``. Everything after signup or login is keyed by the
``atstudy`` cookie, never by an id in the request, so a participant can only read and change
their own record. Professor logins (``atsession``) play no part here.
"""

from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, Cookie, Response, status
from pydantic import BaseModel, EmailStr, Field, field_validator

from app.config import get_settings
from app.persistence.models import StudyParticipantRow
from app.study import accounts, data
from app.study.accounts import STUDY_STEPS, StudyArm, StudyStep
from app.web.routes.api.deps import CurrentUser, DbSession, owned_course

COOKIE_NAME = "atstudy"
USERNAME = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")
MIN_PASSWORD_LENGTH = 8

router = APIRouter(prefix="/study/{course_id}", tags=["study"])

StudyCookie = Annotated[str | None, Cookie(alias=COOKIE_NAME)]


class StudySignupRequest(BaseModel):
    username: str
    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)

    @field_validator("username")
    @classmethod
    def _username_shape(cls, value: str) -> str:
        value = value.strip()
        if not USERNAME.fullmatch(value):
            raise ValueError("3-32 letters, digits, dots, dashes or underscores.")
        return value


class StudyLoginRequest(BaseModel):
    #: The username or the email.
    login: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=128)


class StudyForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=1, max_length=320)


class StudyResetPasswordRequest(BaseModel):
    token: str = Field(min_length=1, max_length=256)
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)


class StudyStepRequest(BaseModel):
    done: bool = True


class StudyLearnerOut(BaseModel):
    student_id: int
    resume_token: str


class StudyParticipantOut(BaseModel):
    code: str
    username: str
    email: str
    arm: StudyArm
    steps: dict[StudyStep, bool]


def _out(row: StudyParticipantRow) -> StudyParticipantOut:
    steps = row.steps or {}
    return StudyParticipantOut(
        code=row.code,
        username=row.username,
        email=row.email,
        arm=row.arm,  # type: ignore[arg-type]
        steps={step: True for step in STUDY_STEPS if steps.get(step)},  # type: ignore[misc]
    )


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(accounts.SESSION_LIFETIME.total_seconds()),
        httponly=True,
        samesite="lax",
        # As the professor cookie: plain HTTP only in development (`app/auth/backend.py`).
        secure=not get_settings().is_development,
        path="/",
    )


@router.post("/signup", response_model=StudyParticipantOut, status_code=status.HTTP_201_CREATED)
def signup(
    session: DbSession, course_id: int, body: StudySignupRequest, response: Response
) -> StudyParticipantOut:
    """Create the participant's account, draw their practice arm, and log them in."""
    row = accounts.register(
        session,
        course_id,
        username=body.username,
        email=str(body.email),
        password=body.password,
    )
    token = accounts.open_session(session, row)
    session.commit()
    _set_cookie(response, token)
    return _out(row)


@router.post("/login", response_model=StudyParticipantOut)
def login(
    session: DbSession, course_id: int, body: StudyLoginRequest, response: Response
) -> StudyParticipantOut:
    row = accounts.authenticate(session, course_id, body.login, body.password)
    token = accounts.open_session(session, row)
    session.commit()
    _set_cookie(response, token)
    return _out(row)


@router.post("/password/forgot", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    session: DbSession, course_id: int, body: StudyForgotPasswordRequest
) -> Response:
    """Email a reset link if the address has an account here; 202 either way."""
    accounts.request_password_reset(session, course_id, body.email)
    session.commit()
    return Response(status_code=status.HTTP_202_ACCEPTED)


@router.post("/password/reset", response_model=StudyParticipantOut)
def reset_password(
    session: DbSession, course_id: int, body: StudyResetPasswordRequest, response: Response
) -> StudyParticipantOut:
    """Set a new password from an emailed link, end every other login, and log in here."""
    row = accounts.reset_password(session, course_id, body.token, body.password)
    token = accounts.open_session(session, row)
    session.commit()
    _set_cookie(response, token)
    return _out(row)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(session: DbSession, course_id: int, atstudy: StudyCookie = None) -> Response:
    accounts.close_session(session, atstudy)
    session.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(COOKIE_NAME, path="/")
    return response


@router.get("/me", response_model=StudyParticipantOut)
def me(session: DbSession, course_id: int, atstudy: StudyCookie = None) -> StudyParticipantOut:
    """The logged-in participant; 401 ``study_login_required`` otherwise."""
    return _out(accounts.logged_in(session, course_id, atstudy))


@router.put("/steps/{step}", response_model=StudyParticipantOut)
def set_step(
    session: DbSession,
    course_id: int,
    step: StudyStep,
    body: StudyStepRequest,
    atstudy: StudyCookie = None,
) -> StudyParticipantOut:
    row = accounts.logged_in(session, course_id, atstudy)
    accounts.mark_step(row, step, body.done)
    session.commit()
    return _out(row)


@router.post("/learner", response_model=StudyLearnerOut)
def learner(session: DbSession, course_id: int, atstudy: StudyCookie = None) -> StudyLearnerOut:
    """The classroom learner the adaptive arm trains as, enrolled on first call."""
    row = accounts.logged_in(session, course_id, atstudy)
    student = accounts.classroom_learner(session, row)
    session.commit()
    return StudyLearnerOut(student_id=student.id, resume_token=student.resume_token)


# -- Researcher exports (instructor only) ------------------------------------------------------

#: Mounted with the professor routers (``Depends(current_active_user)``); each route also checks
#: that the course is the instructor's own, so another account's course is a 404.
professor_router = APIRouter(prefix="/courses/{course_id}/study", tags=["study"])


def _csv_response(name: str, course_id: int, body: str) -> Response:
    filename = f"study-course{course_id}-{name}.csv"
    return Response(
        content=body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@professor_router.get("/participants.csv", response_class=Response)
def export_participants(session: DbSession, user: CurrentUser, course_id: int) -> Response:
    """One row per participant: code, arm, signup and step completion times. No identifiers."""
    owned_course(session, user, course_id)
    return _csv_response("participants", course_id, data.participants_csv(session, course_id))


@professor_router.get("/responses.csv", response_class=Response)
def export_responses(session: DbSession, user: CurrentUser, course_id: int) -> Response:
    """Every pre-test, post-test and static-practice answer, retakes included."""
    owned_course(session, user, course_id)
    return _csv_response("responses", course_id, data.responses_csv(session, course_id))


@professor_router.get("/adaptive-practice.csv", response_class=Response)
def export_adaptive_practice(session: DbSession, user: CurrentUser, course_id: int) -> Response:
    """Every question the adaptive arm's participants were served, with mastery before/after."""
    owned_course(session, user, course_id)
    return _csv_response(
        "adaptive-practice", course_id, data.adaptive_practice_csv(session, course_id)
    )


@professor_router.get("/tutorial-views.csv", response_class=Response)
def export_tutorial_views(session: DbSession, user: CurrentUser, course_id: int) -> Response:
    """Every tutorial block the adaptive arm's participants were shown (adaptive feedback)."""
    owned_course(session, user, course_id)
    return _csv_response("tutorial-views", course_id, data.tutorial_views_csv(session, course_id))

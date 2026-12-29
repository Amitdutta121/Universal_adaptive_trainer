"""Study participant accounts: signup, login sessions, arm assignment and step progress.

A participant signs up once per course with a username, email and password, and is
assigned a practice arm by sign-up order (alternating, ADR-092). They log in again with the
username or the email plus the password. A login is an opaque random token in an HTTP-only
cookie; only its SHA-256 is stored, and logout deletes it, so a copied cookie stops working at
once (as professor logins, ADR-061). A forgotten password is reset through a one-hour,
single-use emailed link (ADR-103). Expired logins and links are deleted whenever a new one is made.
"""

from __future__ import annotations

import hashlib
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal, get_args

from fastapi_users.password import PasswordHelper
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.auth.email import send_study_password_reset_email
from app.auth.headers import GatewayIdentity
from app.errors import (
    StudyAccountExistsError,
    StudyBadCredentialsError,
    StudyLoginRequiredError,
    StudyResetLinkInvalidError,
)
from app.persistence.models import (
    StudentRow,
    StudyParticipantRow,
    StudyPasswordResetRow,
    StudySessionRow,
)
from app.persistence.repositories import CourseRepository

StudyArm = Literal["adaptive", "static"]
StudyStep = Literal["consent", "demographics", "pretest", "practice", "posttest", "survey"]
STUDY_STEPS: tuple[str, ...] = get_args(StudyStep)

#: How long a study login lasts. A participant may spread the steps over several days.
SESSION_LIFETIME = timedelta(days=7)
#: How long an emailed password-reset link works.
RESET_LIFETIME = timedelta(hours=1)

#: Username length limits, as the signup form's (``app/web/routes/api/study.py``).
USERNAME_MIN, USERNAME_MAX = 3, 32
DISPLAY_NAME_MAX = 80

_passwords = PasswordHelper()


def _now() -> datetime:
    return datetime.now(UTC)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _aware(value: datetime) -> datetime:
    """SQLite hands back naive datetimes; compare them in UTC."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def arm_for_signup(session: Session, course_id: int) -> StudyArm:
    """The practice arm by sign-up order in the course (ADR-092): odd-numbered participants
    (1st, 3rd, ...) are non-adaptive (``static``), even-numbered ones are ``adaptive``."""
    signed_up = session.scalar(
        select(func.count())
        .select_from(StudyParticipantRow)
        .where(StudyParticipantRow.course_id == course_id)
    )
    number = (signed_up or 0) + 1
    return "static" if number % 2 == 1 else "adaptive"


def _new_code(session: Session) -> str:
    while True:
        code = f"P-{secrets.token_hex(4).upper()}"
        if (
            session.scalar(select(StudyParticipantRow.id).where(StudyParticipantRow.code == code))
            is None
        ):
            return code


def register(
    session: Session,
    course_id: int,
    *,
    username: str,
    email: str,
    password: str,
) -> StudyParticipantRow:
    """A new participant, given the next arm in sign-up order.

    Raises when the username or email is taken.
    """
    CourseRepository(session).get(course_id)
    username, email = username.strip().lower(), email.strip().lower()
    taken = session.scalars(
        select(StudyParticipantRow).where(
            StudyParticipantRow.course_id == course_id,
            or_(StudyParticipantRow.username == username, StudyParticipantRow.email == email),
        )
    ).all()
    if any(row.username == username for row in taken):
        raise StudyAccountExistsError("That username is already taken.")
    if taken:
        raise StudyAccountExistsError("An account with that email already exists. Log in instead.")
    return _create(session, course_id, username=username, email=email, password=password)


def _create(
    session: Session,
    course_id: int,
    *,
    username: str,
    email: str,
    password: str,
    external_id: uuid.UUID | None = None,
    display_name: str | None = None,
) -> StudyParticipantRow:
    """Insert a participant with a new ``P-`` code and the next arm in sign-up order."""
    row = StudyParticipantRow(
        course_id=course_id,
        code=_new_code(session),
        username=username,
        email=email,
        hashed_password=_passwords.hash(password),
        arm=arm_for_signup(session, course_id),
        steps={},
        external_id=external_id,
        display_name=display_name,
    )
    session.add(row)
    session.flush()
    return row


def _clip_display_name(name: str) -> str | None:
    return name.strip()[:DISPLAY_NAME_MAX] or None


def _gateway_username(session: Session, course_id: int, email: str) -> str:
    """The NetID (the email's local part) as a username, made unique in this course."""
    base = re.sub(r"[^a-z0-9_.-]", "", email.split("@", 1)[0].lower())[:USERNAME_MAX]
    base = base if len(base) >= USERNAME_MIN else (base + "user")[:USERNAME_MAX]
    taken = set(
        session.scalars(
            select(StudyParticipantRow.username).where(
                StudyParticipantRow.course_id == course_id,
                StudyParticipantRow.username.like(f"{base[: USERNAME_MAX - 4]}%"),
            )
        )
    )
    candidate, number = base, 1
    while candidate in taken:
        number += 1
        suffix = f"-{number}"
        candidate = base[: USERNAME_MAX - len(suffix)] + suffix
    return candidate


def gateway_participant(
    session: Session, course_id: int, external_id: uuid.UUID
) -> StudyParticipantRow:
    """Header mode: this gateway user's participant in the course; raises when not joined."""
    row = session.scalar(
        select(StudyParticipantRow).where(
            StudyParticipantRow.course_id == course_id,
            StudyParticipantRow.external_id == external_id,
        )
    )
    if row is None:
        raise StudyLoginRequiredError("Join the study to continue.")
    return row


def gateway_participations(session: Session, external_id: uuid.UUID) -> list[StudyParticipantRow]:
    """Header mode: every course's participant this gateway user is."""
    return list(
        session.scalars(
            select(StudyParticipantRow)
            .where(StudyParticipantRow.external_id == external_id)
            .order_by(StudyParticipantRow.course_id)
        )
    )


def join(
    session: Session, course_id: int, identity: GatewayIdentity
) -> tuple[StudyParticipantRow, bool]:
    """Header mode: the gateway user's participant in this course, and whether it is new.

    Matched by ``(course_id, external_id)``; else a participant here with the same email and
    no ``external_id`` (a password signup) is linked; else a new one is created exactly as a
    signup is (next arm in sign-up order, new code), with an unusable random password.
    """
    CourseRepository(session).get(course_id)
    existing = session.scalar(
        select(StudyParticipantRow).where(
            StudyParticipantRow.course_id == course_id,
            StudyParticipantRow.external_id == identity.external_id,
        )
    )
    if existing is not None:
        return existing, False
    by_email = session.scalar(
        select(StudyParticipantRow).where(
            StudyParticipantRow.course_id == course_id,
            StudyParticipantRow.email == identity.email,
        )
    )
    if by_email is not None:
        if by_email.external_id is not None:
            raise StudyAccountExistsError(
                "Another account with this email has already joined this study."
            )
        by_email.external_id = identity.external_id
        if not by_email.display_name:
            by_email.display_name = _clip_display_name(identity.name)
        session.flush()
        return by_email, False
    row = _create(
        session,
        course_id,
        username=_gateway_username(session, course_id, identity.email),
        email=identity.email,
        password=secrets.token_urlsafe(32),
        external_id=identity.external_id,
        display_name=_clip_display_name(identity.name),
    )
    return row, True


def authenticate(
    session: Session, course_id: int, login: str, password: str
) -> StudyParticipantRow:
    """The participant whose username or email is ``login`` and whose password matches."""
    login = login.strip().lower()
    row = session.scalar(
        select(StudyParticipantRow).where(
            StudyParticipantRow.course_id == course_id,
            or_(StudyParticipantRow.username == login, StudyParticipantRow.email == login),
        )
    )
    if row is None:
        _passwords.hash(password)  # Same work as a real check, so timing does not reveal accounts.
        raise StudyBadCredentialsError("Incorrect username, email or password.")
    verified, updated_hash = _passwords.verify_and_update(password, row.hashed_password)
    if not verified:
        raise StudyBadCredentialsError("Incorrect username, email or password.")
    if updated_hash is not None:
        row.hashed_password = updated_hash
    return row


def purge_expired(session: Session) -> None:
    """Delete every expired login and reset link; neither can be used any more."""
    now = _now()
    session.execute(delete(StudySessionRow).where(StudySessionRow.expires_at <= now))
    session.execute(delete(StudyPasswordResetRow).where(StudyPasswordResetRow.expires_at <= now))


def open_session(session: Session, participant: StudyParticipantRow) -> str:
    """Start a login for ``participant``; returns the token for the cookie."""
    purge_expired(session)
    token = secrets.token_urlsafe(32)
    session.add(
        StudySessionRow(
            token_hash=_hash_token(token),
            participant_id=participant.id,
            expires_at=_now() + SESSION_LIFETIME,
        )
    )
    return token


def close_session(session: Session, token: str | None) -> None:
    if token:
        session.execute(
            delete(StudySessionRow).where(StudySessionRow.token_hash == _hash_token(token))
        )


def logged_in(session: Session, course_id: int, token: str | None) -> StudyParticipantRow:
    """The participant the cookie logs in, in this course; raises when there is none."""
    login = session.get(StudySessionRow, _hash_token(token)) if token else None
    if login is None or _aware(login.expires_at) <= _now():
        raise StudyLoginRequiredError("Log in to continue the study.")
    participant = session.get(StudyParticipantRow, login.participant_id)
    if participant is None or participant.course_id != course_id:
        raise StudyLoginRequiredError("Log in to continue the study.")
    return participant


def request_password_reset(session: Session, course_id: int, email: str) -> None:
    """Email a reset link to this course's participant with ``email``, if there is one.

    The route answers the same either way, so it never reveals whether an account exists. A new
    link replaces any earlier one.
    """
    purge_expired(session)
    participant = session.scalar(
        select(StudyParticipantRow).where(
            StudyParticipantRow.course_id == course_id,
            StudyParticipantRow.email == email.strip().lower(),
        )
    )
    if participant is None:
        return
    session.execute(
        delete(StudyPasswordResetRow).where(StudyPasswordResetRow.participant_id == participant.id)
    )
    token = secrets.token_urlsafe(32)
    session.add(
        StudyPasswordResetRow(
            token_hash=_hash_token(token),
            participant_id=participant.id,
            expires_at=_now() + RESET_LIFETIME,
        )
    )
    session.flush()
    send_study_password_reset_email(participant.email, course_id, token)


def reset_password(
    session: Session, course_id: int, token: str, password: str
) -> StudyParticipantRow:
    """Set a new password from a reset link, use the link up, and end every existing login."""
    reset = session.get(StudyPasswordResetRow, _hash_token(token))
    participant = session.get(StudyParticipantRow, reset.participant_id) if reset else None
    if (
        reset is None
        or _aware(reset.expires_at) <= _now()
        or participant is None
        or participant.course_id != course_id
    ):
        raise StudyResetLinkInvalidError(
            "This reset link has expired or was already used. Ask for a new one."
        )
    participant.hashed_password = _passwords.hash(password)
    session.execute(
        delete(StudyPasswordResetRow).where(StudyPasswordResetRow.participant_id == participant.id)
    )
    session.execute(delete(StudySessionRow).where(StudySessionRow.participant_id == participant.id))
    return participant


def mark_step(participant: StudyParticipantRow, step: StudyStep, done: bool) -> None:
    """Record when ``step`` was first completed (an ISO-8601 UTC time), or forget it."""
    steps = dict(participant.steps or {})
    if done:
        if not steps.get(step):
            steps[step] = _now().isoformat()
    else:
        steps.pop(step, None)
    participant.steps = steps


def step_completed_at(participant: StudyParticipantRow, step: str) -> str | None:
    """When ``step`` was completed, or ``None``; a step marked before times were kept is ``""``."""
    value = (participant.steps or {}).get(step)
    if not value:
        return None
    return value if isinstance(value, str) else ""


def classroom_learner(session: Session, participant: StudyParticipantRow) -> StudentRow:
    """The classroom student the adaptive arm trains as, enrolled the first time it is needed.

    Named ``username (P-XXXXXXXX)``: classroom names are unique across courses, and a
    username is unique only within one course's study. A student deleted since (a reset
    database) is enrolled again.
    """
    student = session.get(StudentRow, participant.student_id) if participant.student_id else None
    if student is None:
        student = StudentRow(
            display_name=f"{participant.username} ({participant.code})",
            email=participant.email,
        )
        session.add(student)
        session.flush()
        participant.student_id = student.id
    student.external_id = participant.external_id
    return student

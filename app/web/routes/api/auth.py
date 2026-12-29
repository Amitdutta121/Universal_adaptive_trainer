"""Professor accounts: login/logout, public registration, email verification, password reset.

All of it is fastapi-users' own routers (ADR-061); nothing here hand-rolls a signup step.

- ``POST /register`` creates an active, *unverified* account and emails a verification link.
  It runs ``create(safe=True)``, so a posted ``is_superuser``, ``is_verified`` or ``is_active``
  is ignored. An existing email is a 400, which does reveal that the address has an account.
- ``POST /request-verify-token`` and ``POST /verify`` send and redeem that link.
- ``POST /forgot-password`` answers 202 whether or not the email has an account;
  ``POST /reset-password`` redeems the emailed token.

An unverified account can log in and use the Studio; only the routes that spend LLM or
embedder credit require a verified one (:func:`app.auth.backend.current_verified_user`).

In header mode (``AUTH_MODE=header``, ADR-105) the gateway authenticates: every router above is
404, ``/whoami`` says who the headers name, and ``/me`` resolves the professor from them.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi_users import schemas
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.backend import (
    auth_backend,
    current_active_user,
    fastapi_users,
    resolve_professor,
)
from app.auth.headers import gateway_identity, require_header_mode, require_password_mode
from app.config import get_settings
from app.persistence.async_database import get_async_session
from app.persistence.models import UserRow


class UserRead(schemas.BaseUser[uuid.UUID]):
    """The account as the API shows it."""


class UserCreate(schemas.CreateUpdateDictModel):
    """What a registration posts: an email and a password, nothing else.

    Narrower than ``BaseUserCreate``, so the public schema does not even list
    ``is_superuser``/``is_verified``/``is_active``. A body that sends them anyway has them
    ignored here, and ``create(safe=True)`` would drop them regardless.
    """

    email: EmailStr
    password: str


router = APIRouter(prefix="/auth", tags=["auth"])
#: Login, logout, registration, verification and password reset: 404 in header mode.
_PASSWORD_ONLY = [Depends(require_password_mode)]
router.include_router(fastapi_users.get_auth_router(auth_backend), dependencies=_PASSWORD_ONLY)
router.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),  # type: ignore[type-var]
    dependencies=_PASSWORD_ONLY,
)
router.include_router(fastapi_users.get_verify_router(UserRead), dependencies=_PASSWORD_ONLY)
router.include_router(fastapi_users.get_reset_password_router(), dependencies=_PASSWORD_ONLY)


class AuthModeOut(BaseModel):
    mode: Literal["password", "header"]
    #: Where logout sends the browser in header mode; ``None`` hides logout.
    logout_url: str | None


@router.get("/mode", response_model=AuthModeOut)
def read_auth_mode() -> AuthModeOut:
    """Public, both modes: how the frontend should authenticate."""
    settings = get_settings()
    # TODO(real): gateway logout fails with Keycloak 400 missing id_token_hint
    # (waiting on the gateway admin).
    return AuthModeOut(mode=settings.auth_mode, logout_url=settings.gateway_logout_url)


class WhoAmIOut(BaseModel):
    role: Literal["professor", "student"]
    email: str
    name: str
    external_id: uuid.UUID


@router.get("/whoami", response_model=WhoAmIOut, dependencies=[Depends(require_header_mode)])
async def whoami(
    request: Request, session: Annotated[AsyncSession, Depends(get_async_session)]
) -> WhoAmIOut:
    """Header mode: who the gateway headers name, and whether that is a granted professor.

    401 without valid headers. Never creates or promotes an account.
    """
    identity = gateway_identity(request)
    if identity is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    professor = await resolve_professor(session, identity)
    return WhoAmIOut(
        role="professor" if professor is not None else "student",
        email=identity.email,
        name=identity.name,
        external_id=identity.external_id,
    )


class CurrentUserOut(BaseModel):
    """``/me``. A plain ``str`` email, unlike :class:`UserRead`: the seeded developer account's
    ``dev@local.test`` is not a deliverable address and must still be readable."""

    id: uuid.UUID
    email: str
    is_verified: bool
    #: An admin: may change instance-wide model settings (Task 42).
    is_superuser: bool = False


@router.get("/me", response_model=CurrentUserOut)
def read_current_user(user: Annotated[UserRow, Depends(current_active_user)]) -> CurrentUserOut:
    """The frontend's session check: 401 with no cookie, the professor's account otherwise.

    In header mode: 401 without gateway headers, 403 ``not_professor`` for a student.

    ``is_verified`` drives the Studio's "verify your email" banner.
    """
    return CurrentUserOut(
        id=user.id,
        email=user.email,
        is_verified=user.is_verified,
        is_superuser=user.is_superuser,
    )

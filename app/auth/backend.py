"""The cookie transport, the database session strategy, and the current-user dependencies.

The strategy is database-backed (an :class:`~app.persistence.models.AccessTokenRow`
per login) rather than JWT: logout deletes the row, so a copied cookie value
stops working immediately instead of surviving until a token's expiry.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from inspect import Parameter, Signature, signature
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status
from fastapi_users import FastAPIUsers
from fastapi_users.authentication import AuthenticationBackend, CookieTransport
from fastapi_users.authentication.strategy.db import AccessTokenDatabase, DatabaseStrategy
from fastapi_users_db_sqlalchemy.access_token import SQLAlchemyAccessTokenDatabase
from makefun import with_signature
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.headers import GatewayIdentity, gateway_identity
from app.auth.users import get_user_manager
from app.config import get_settings
from app.errors import EmailNotVerifiedError, NotProfessorError
from app.persistence.async_database import get_async_session
from app.persistence.models import AccessTokenRow, UserRow

#: How long a login stays valid without re-authenticating.
SESSION_LIFETIME_SECONDS = 60 * 60 * 12

COOKIE_NAME = "atsession"


async def get_access_token_db(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> AsyncIterator[SQLAlchemyAccessTokenDatabase[AccessTokenRow]]:
    yield SQLAlchemyAccessTokenDatabase(session, AccessTokenRow)


def get_database_strategy(
    access_token_db: Annotated[AccessTokenDatabase[AccessTokenRow], Depends(get_access_token_db)],
) -> DatabaseStrategy[UserRow, uuid.UUID, AccessTokenRow]:
    return DatabaseStrategy(access_token_db, lifetime_seconds=SESSION_LIFETIME_SECONDS)


cookie_transport = CookieTransport(
    cookie_name=COOKIE_NAME,
    cookie_max_age=SESSION_LIFETIME_SECONDS,
    # Plain HTTP in development (no TLS on localhost); the frontend rewrite
    # (`frontend/next.config.ts`) keeps every request same-origin regardless,
    # so `samesite="lax"` is enough -- this only needs to loosen for HTTPS.
    cookie_secure=get_settings().secure_cookies,
    cookie_samesite="lax",
)

auth_backend = AuthenticationBackend(
    name="cookie",
    transport=cookie_transport,
    get_strategy=get_database_strategy,
)

fastapi_users = FastAPIUsers[UserRow, uuid.UUID](get_user_manager, [auth_backend])

#: The password-mode dependency, exactly as fastapi-users builds it.
_cookie_active_user = fastapi_users.current_user(active=True)


async def header_professor(request: Request, session: AsyncSession) -> UserRow:
    """The professor the gateway headers name (ADR-105); never reads a cookie.

    401 without valid headers, 403 ``not_professor`` for anyone else. Headers never create or
    promote an account: a professor is a ``UserRow`` granted by ``app.auth.grant_professor``.
    """
    identity = gateway_identity(request)
    if identity is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    user = await resolve_professor(session, identity)
    if user is None:
        raise NotProfessorError("This account is not an instructor account.")
    return user


async def resolve_professor(session: AsyncSession, identity: GatewayIdentity) -> UserRow | None:
    """The active professor for ``identity``, linking a pre-granted account on first login.

    By ``external_id`` first; else an active account with no ``external_id`` whose email matches
    (case-insensitively) gets this id, once. A later email change keeps the id match.
    """
    user = await session.scalar(select(UserRow).where(UserRow.external_id == identity.external_id))
    if user is None:
        user = await session.scalar(
            select(UserRow).where(
                UserRow.external_id.is_(None),
                func.lower(UserRow.email) == identity.email,
                UserRow.is_active.is_(True),
            )
        )
        if user is None:
            return None
        user.external_id = identity.external_id
        await session.commit()
    return user if user.is_active else None


@with_signature(
    Signature(
        [
            Parameter("request", Parameter.POSITIONAL_OR_KEYWORD, annotation=Request),
            Parameter(
                "auth_session",
                Parameter.POSITIONAL_OR_KEYWORD,
                default=Depends(get_async_session),
            ),
            *signature(_cookie_active_user).parameters.values(),
        ]
    )
)
async def current_active_user(
    request: Request, auth_session: AsyncSession, **cookie: Any
) -> UserRow:
    """The logged-in professor, in either ``AUTH_MODE`` (ADR-105).

    Password mode hands every argument to fastapi-users' own ``current_user(active=True)``
    unchanged. Header mode resolves the professor from the gateway headers and never looks at
    the cookie (FastAPI still parses it out of the request, but nothing reads it).
    """
    if get_settings().auth_mode == "header":
        return await header_professor(request, auth_session)
    return await _cookie_active_user(**cookie)


async def current_verified_user(
    user: Annotated[UserRow, Depends(current_active_user)],
) -> UserRow:
    """``current_user(active=True, verified=True)``, with a 403 the Studio can show.

    Guards every route that spends money on the LLM or the embedder (ADR-061). An account that
    has not confirmed its email can log in and use the rest of the Studio. fastapi-users' own
    ``verified=True`` answers a bare 403 with no reason; this one says what to do. While
    ``REQUIRE_EMAIL_VERIFICATION`` is off it lets every active account through.
    """
    if get_settings().require_email_verification and not user.is_verified:
        raise EmailNotVerifiedError(
            "Verify your email address to use AI features.",
            detail=(
                f"We sent a verification link to {user.email}. Open it, or ask for a new one "
                "from the banner at the top of the Studio."
            ),
        )
    return user

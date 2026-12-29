"""Grant professor access for header mode (ADR-105); works in either ``AUTH_MODE``.

Behind the UNR gateway nobody becomes a professor by logging in: a professor is a ``UserRow``
an operator made here. Two forms::

    # Pre-grant by email: an active, verified account with an unusable password and no
    # external_id; the first gateway login with this email links its Keycloak id. No-op if the
    # account exists.
    python -m app.auth.grant_professor --email someone@unr.edu

    # Attach a Keycloak id to an existing account (e.g. a password-mode account).
    python -m app.auth.grant_professor --account you@example.edu --external-id <uuid>

Nothing secret is printed: the random password is never shown or stored in clear.
"""

from __future__ import annotations

import argparse
import asyncio
import secrets
import sys
import uuid

from fastapi_users import schemas
from fastapi_users.exceptions import UserNotExists
from fastapi_users.password import PasswordHelper
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from pydantic import ValidationError
from sqlalchemy import select

from app.auth.users import UserManager
from app.persistence.async_database import get_async_engine, get_async_session_factory
from app.persistence.database import init_db
from app.persistence.models import UserRow


class GrantProfessorError(Exception):
    """A reason the grant was refused, worded for the operator."""


async def grant_by_email(email: str) -> tuple[UserRow, bool]:
    """The account for ``email``, created if missing; and whether it was created."""
    try:
        user_create = schemas.BaseUserCreate(
            email=email.strip().lower(),
            password=secrets.token_urlsafe(32),
            is_verified=True,
        )
    except ValidationError as exc:
        raise GrantProfessorError(f"Invalid email address: {email}") from exc
    init_db()
    async with get_async_session_factory()() as session:
        manager = UserManager(SQLAlchemyUserDatabase(session, UserRow), PasswordHelper())
        try:
            return await manager.get_by_email(user_create.email), False
        except UserNotExists:
            pass
        # safe=False: the operator sets is_verified, which a public request never may.
        return await manager.create(user_create, safe=False), True


async def attach_external_id(account: str, external_id: uuid.UUID) -> UserRow:
    """Set ``external_id`` on the existing account ``account`` (an email)."""
    init_db()
    async with get_async_session_factory()() as session:
        manager = UserManager(SQLAlchemyUserDatabase(session, UserRow), PasswordHelper())
        try:
            user = await manager.get_by_email(account.strip())
        except UserNotExists as exc:
            raise GrantProfessorError(f"No account for {account}.") from exc
        holder = await session.scalar(select(UserRow).where(UserRow.external_id == external_id))
        if holder is not None and holder.id != user.id:
            raise GrantProfessorError(f"{external_id} is already attached to {holder.email}.")
        if user.external_id is not None and user.external_id != external_id:
            raise GrantProfessorError(
                f"{user.email} is already attached to {user.external_id}; not replacing it."
            )
        user.external_id = external_id
        user.is_active = True
        await session.commit()
        return user


async def _run(args: argparse.Namespace) -> str:
    try:
        if args.email:
            user, created = await grant_by_email(args.email)
            if created:
                return f"Granted professor {user.email} ({user.id}); links on first gateway login."
            return f"{user.email} already has an account ({user.id}); nothing changed."
        user = await attach_external_id(args.account, args.external_id)
        return f"Attached {user.external_id} to professor {user.email} ({user.id})."
    finally:
        await get_async_engine().dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.auth.grant_professor",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    form = parser.add_mutually_exclusive_group(required=True)
    form.add_argument("--email", help="pre-grant this email; links on first gateway login")
    form.add_argument("--account", help="email of an existing account to attach an id to")
    parser.add_argument("--external-id", type=uuid.UUID, help="Keycloak user id (with --account)")
    args = parser.parse_args(argv)
    if args.account and args.external_id is None:
        parser.error("--account needs --external-id")
    if args.email and args.external_id is not None:
        parser.error("--external-id goes with --account, not --email")
    try:
        print(asyncio.run(_run(args)))
    except GrantProfessorError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

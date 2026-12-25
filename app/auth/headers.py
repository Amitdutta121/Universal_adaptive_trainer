"""The identity the UNR gateway puts on each request in header mode (ADR-105).

The gateway (Keycloak behind mod_auth_openidc) sets ``X-Auth-User-Id`` (the Keycloak UUID, the
account key), ``X-Auth-Email`` and ``X-Auth-Name``; ``X-Auth-Groups`` is ignored. Caddy strips
these headers from every request that does not come from the gateway, so the app trusts them.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from email_validator import EmailNotValidError, validate_email
from fastapi import HTTPException, status
from starlette.requests import HTTPConnection

from app.config import get_settings

USER_ID_HEADER = "X-Auth-User-Id"
EMAIL_HEADER = "X-Auth-Email"
NAME_HEADER = "X-Auth-Name"


@dataclass(frozen=True)
class GatewayIdentity:
    external_id: uuid.UUID
    #: Lowercased.
    email: str
    name: str


def decode_header_name(raw: str) -> str:
    """The gateway sends UTF-8 bytes, which Starlette decodes as Latin-1; undo that.

    A value that is not UTF-8 underneath (a plain Latin-1 name) is kept as it came.
    """
    try:
        return raw.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return raw


def gateway_identity(connection: HTTPConnection) -> GatewayIdentity | None:
    """The request's gateway identity, or ``None`` when the headers are missing or invalid.

    A missing or malformed user id, or a missing or malformed email, is ``None``: both are
    needed (the id as the key, the email to link a pre-granted account and to show).
    """
    raw_id = connection.headers.get(USER_ID_HEADER, "").strip()
    raw_email = connection.headers.get(EMAIL_HEADER, "").strip()
    if not raw_id or not raw_email:
        return None
    try:
        external_id = uuid.UUID(raw_id)
    except ValueError:
        return None
    try:
        validate_email(raw_email, check_deliverability=False)
    except EmailNotValidError:
        return None
    name = decode_header_name(connection.headers.get(NAME_HEADER, "")).strip()
    return GatewayIdentity(external_id=external_id, email=raw_email.lower(), name=name)


def require_password_mode() -> None:
    """A route that exists only with the app's own logins: 404 in header mode."""
    if get_settings().auth_mode == "header":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)


def require_header_mode() -> None:
    """A route that exists only behind the gateway: 404 in password mode."""
    if get_settings().auth_mode != "header":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)

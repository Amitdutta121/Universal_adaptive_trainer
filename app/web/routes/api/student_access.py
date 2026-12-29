"""Who a student request comes from, and how often they may run code (ADR-106).

In header mode (ADR-105) every student route needs the gateway's identity. In password mode
(local development) students stay anonymous, as before.
"""

from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from threading import Lock
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.auth.headers import GatewayIdentity, gateway_identity
from app.config import get_settings
from app.errors import RateLimitedError

RATE_WINDOW_SECONDS = 60.0


def student_identity(request: Request) -> GatewayIdentity | None:
    """The gateway user in header mode (401 without one); ``None`` in password mode."""
    if get_settings().auth_mode != "header":
        return None
    identity = gateway_identity(request)
    if identity is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    return identity


StudentIdentity = Annotated[GatewayIdentity | None, Depends(student_identity)]

#: Recent code executions per user. In memory: production runs one backend process.
_recent: defaultdict[uuid.UUID, deque[float]] = defaultdict(deque)
_lock = Lock()


def limit_code_runs(identity: StudentIdentity) -> None:
    """Refuse (429) a user who has run or submitted answers too often in the last minute."""
    if identity is None:
        return
    now = time.monotonic()
    with _lock:
        recent = _recent[identity.external_id]
        while recent and now - recent[0] >= RATE_WINDOW_SECONDS:
            recent.popleft()
        if len(recent) >= get_settings().student_runs_per_minute:
            raise RateLimitedError("Too many runs in a short time. Wait a minute and try again.")
        recent.append(now)

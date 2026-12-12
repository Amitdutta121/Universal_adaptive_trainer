"""Shared test fixtures.

Tests run against a temporary SQLite file and test-mode settings, so no test can
touch the developer's ``data/`` directory.

Settings are injected by setting environment variables and clearing the
``get_settings`` cache, rather than by patching the function: many modules do
``from app.config import get_settings``, so rebinding the attribute would leave
those references pointing at the original. Environment variables also take
precedence over a developer's ``.env``, which keeps results machine-independent.
"""

from __future__ import annotations

import os
import shutil
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

#: Pinned before any app module is imported: some values are read at import time
#: (``app.generation.principles.COMMON_SYSTEM`` names the runner's packages), so pinning them
#: only per test would leave those built from the developer's ``.env``.
IMPORT_TIME_ENV: dict[str, str] = {
    # A developer's EXECUTOR=piston must not make the suite need a running sandbox; the
    # sandbox has its own tests (tests/graders/test_piston.py), which build their executor.
    "EXECUTOR": "local",
    "EXECUTOR_PACKAGES": "numpy,pandas,matplotlib",
    # Every type stays on in the suite, so tests of a retired type's machinery still run;
    # tests/test_retired_types.py checks the retirement itself (ADR-087).
    "RETIRED_QUESTION_TYPES": "",
}
os.environ.update(IMPORT_TIME_ENV)

import pytest
from fastapi import Depends, FastAPI, Header
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.auth.backend import current_active_user
from app.config import Settings, get_settings
from app.persistence import async_database, database
from app.persistence.models import UserRow
from app.web.routes.api import deps

TEST_ENV: dict[str, str] = {
    "ENVIRONMENT": "test",
    # Docling is slow and downloads models; the suite parses into page-text chunks.
    "BOOK_PARSER": "pages",
    "DEBUG": "true",
    "LOG_LEVEL": "WARNING",
    "DATABASE_ECHO": "false",
    "LLM_PROVIDER": "none",
    "LLM_API_KEY": "",
    "LLM_BASE_URL": "",
    "LLM_ROUTE": "openrouter",
    "AZURE_BASE_URL": "",
    "AZURE_API_KEY": "",
    # Pinned for the same reason as the LLM variables above: a developer who has
    # enabled batch re-runs in their own ``.env`` must not thereby change what
    # the suite tests -- and must never have a test reach a real provider.
    "JUDGE_BATCH_ENABLED": "false",
    "JUDGE_BATCH_API_KEY": "",
    "JUDGE_BATCH_MODEL": "",
    # Live tutorials queue model calls from student answers; tests that want them opt in.
    "TUTORIALS_LIVE": "false",
    **IMPORT_TIME_ENV,
    "CORS_ALLOW_ORIGINS": "http://localhost:5173",
    # A developer's SMTP settings must never make the suite send real email.
    "EMAIL_BACKEND": "console",
    "PUBLIC_APP_URL": "",
    # Verification is off by default for now; the suite keeps testing the full flow
    # (test_registration.py tests the default separately).
    "REQUIRE_EMAIL_VERIFICATION": "true",
    # Judge repair policy is pinned permissive here so that the tests which
    # exercise the learning *mechanism* are not also asserting the *policy*
    # (ADR-042). The threshold and the acceptance gate have their own tests,
    # which set these explicitly; a developer changing the shipped policy must
    # not thereby silently change what every other test is measuring.
    "JUDGE_REPAIR_MIN_DISAGREEMENTS": "1",
    "JUDGE_REPAIR_GATE_ENABLED": "false",
}


@pytest.fixture(scope="session")
def _migrated_database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One SQLite file brought to the head revision, once per session.

    Running all the migrations costs ~0.5 s; every test copies this file instead. A test
    still gets its own database, and ``init_db`` on the copy is a no-op upgrade, so
    migration tests (downgrade, then ``init_db``) work on the copy as before.
    """
    path = tmp_path_factory.mktemp("migrated") / "template.db"
    template_settings = Settings(  # type: ignore[call-arg]
        _env_file=None, environment="test", database_url=f"sqlite:///{path.as_posix()}"
    )
    template_engine = database.create_db_engine(template_settings)
    try:
        database.init_db(template_engine)
    finally:
        template_engine.dispose()
    return path


@pytest.fixture
def settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, _migrated_database: Path
) -> Iterator[Settings]:
    """Test settings pointing at a throwaway SQLite file, already at the head revision."""
    for key, value in TEST_ENV.items():
        monkeypatch.setenv(key, value)
    database_path = tmp_path / "test.db"
    shutil.copyfile(_migrated_database, database_path)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database_path.as_posix()}")
    monkeypatch.setenv("BOOK_UPLOAD_DIR", str(tmp_path / "books"))
    monkeypatch.setenv("FIGURE_DIR", str(tmp_path / "figures"))

    get_settings.cache_clear()
    database.reset_engine_for_testing()
    async_database.reset_async_engine_for_testing()
    try:
        yield get_settings()
    finally:
        get_settings.cache_clear()
        database.reset_engine_for_testing()
        async_database.reset_async_engine_for_testing()


#: A fixed identity every test runs as, so existing tests exercise business
#: logic without each needing to log in. ``tests/test_auth.py`` builds its own
#: app *without* this override to test the real login/protect/logout flow.
_TEST_USER = UserRow(
    # Fixed rather than random: a test module importing ``TEST_PROFESSOR_ID`` loads a
    # second copy of this module, and both copies must name the same professor.
    id=uuid.UUID("00000000-0000-4000-8000-000000000001"),
    email="test-professor@example.com",
    hashed_password="not-a-real-hash",
    is_active=True,
    is_superuser=False,
    is_verified=True,
)

#: Owner to give a course a test builds directly, so requests naming it pass the
#: ownership check (ADR-058). Courses created through the API get it already.
TEST_PROFESSOR_ID = _TEST_USER.id


def _unscoped_course_scope(
    session: deps.DbSession,
    user: Annotated[UserRow, Depends(current_active_user)],
    x_course_id: Annotated[int | None, Header(alias=deps.COURSE_HEADER)] = None,
) -> int | None:
    """The real course check, except that a request without the header stays unscoped.

    Most tests predate courses and call the API without ``X-Course-Id``; the app now
    refuses that (ADR-058). A request that names a course still gets the real
    ownership check, and ``tests/test_course_access.py`` drops this override to test
    the refusal itself.
    """
    return None if x_course_id is None else deps.owned_course(session, user, x_course_id)


@pytest.fixture
def configured_app(settings: Settings) -> FastAPI:
    """A FastAPI app wired to the test settings, pre-authenticated as one professor."""
    from app.main import create_app

    app = create_app(settings)
    app.dependency_overrides[current_active_user] = lambda: _TEST_USER
    app.dependency_overrides[deps._course_scope] = _unscoped_course_scope
    return app


@pytest.fixture
def client(configured_app: FastAPI) -> Iterator[TestClient]:
    """HTTP client that runs the app's lifespan, so the schema is created."""
    with TestClient(configured_app) as test_client:
        yield test_client


@pytest.fixture
def engine(settings: Settings) -> Iterator[Engine]:
    """A standalone engine with the schema created, for persistence-level tests."""
    test_engine = database.create_db_engine(settings)
    database.init_db(test_engine)
    try:
        yield test_engine
    finally:
        test_engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """A session bound to the test engine."""
    with Session(engine, expire_on_commit=False) as db_session:
        yield db_session

"""Header mode (ADR-105): identity from the UNR gateway's ``X-Auth-*`` headers.

Builds the real app with no auth override and ``AUTH_MODE=header``. Professors exist only when
granted (``app.auth.grant_professor``); everyone else the gateway sends is a student, who joins
a course's study as a participant keyed by ``(course_id, external_id)``.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.auth.grant_professor import main as grant_professor
from app.auth.headers import decode_header_name
from app.config import Settings, get_settings
from app.persistence.database import get_session_factory
from app.persistence.models import AccessTokenRow, CourseRow, StudyParticipantRow, UserRow
from app.study import accounts

PROF_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")
PROF_EMAIL = "prof@unr.edu"


def _headers(
    external_id: uuid.UUID | str, email: str, name: str | bytes = "Someone"
) -> dict[str, str | bytes]:
    return {"X-Auth-User-Id": str(external_id), "X-Auth-Email": email, "X-Auth-Name": name}


def _app_client(monkeypatch: pytest.MonkeyPatch, mode: str) -> Iterator[TestClient]:
    monkeypatch.setenv("AUTH_MODE", mode)
    get_settings.cache_clear()
    from app.main import create_app

    with TestClient(create_app(get_settings())) as client:
        yield client


@pytest.fixture
def client(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """The real app in header mode, no dependency overrides."""
    yield from _app_client(monkeypatch, "header")


@pytest.fixture
def password_client(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    yield from _app_client(monkeypatch, "password")


def _add_professor(email: str, external_id: uuid.UUID | None) -> uuid.UUID:
    with get_session_factory()() as session:
        user = UserRow(
            email=email,
            hashed_password="unusable",
            is_active=True,
            is_superuser=False,
            is_verified=True,
            external_id=external_id,
        )
        session.add(user)
        session.commit()
        return user.id


def _add_course(owner_id: uuid.UUID | None = None) -> int:
    with get_session_factory()() as session:
        row = CourseRow(name=f"Course {uuid.uuid4().hex[:6]}", owner_id=owner_id)
        session.add(row)
        session.commit()
        return row.id


def _participants(course_id: int) -> list[StudyParticipantRow]:
    with get_session_factory()() as session:
        return list(
            session.scalars(
                select(StudyParticipantRow).where(StudyParticipantRow.course_id == course_id)
            )
        )


# -- mode ------------------------------------------------------------------------------------


def test_mode_in_header_mode(client: TestClient) -> None:
    assert client.get("/api/auth/mode").json() == {"mode": "header", "logout_url": None}


def test_mode_in_password_mode_and_header_routes_are_404(password_client: TestClient) -> None:
    assert password_client.get("/api/auth/mode").json() == {
        "mode": "password",
        "logout_url": None,
    }
    headers = _headers(PROF_ID, PROF_EMAIL)
    assert password_client.get("/api/auth/whoami", headers=headers).status_code == 404
    assert password_client.get("/api/study/mine", headers=headers).status_code == 404
    course_id = _add_course()
    join = password_client.post(f"/api/study/{course_id}/join", headers=headers)
    assert join.status_code == 404
    # Headers mean nothing in password mode: still a 401 without the cookie.
    assert password_client.get("/api/auth/me", headers=headers).status_code == 401


def test_logout_url_comes_from_settings(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GATEWAY_LOGOUT_URL", "https://gateway.example/logout")
    for client in _app_client(monkeypatch, "header"):
        assert client.get("/api/auth/mode").json()["logout_url"] == (
            "https://gateway.example/logout"
        )


# -- identity --------------------------------------------------------------------------------


def test_missing_headers_are_401(client: TestClient) -> None:
    assert client.get("/api/auth/whoami").status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/courses").status_code == 401
    assert client.get("/api/study/mine").status_code == 401


@pytest.mark.parametrize(
    "headers",
    [
        _headers("not-a-uuid", PROF_EMAIL),
        _headers(PROF_ID, "not-an-email"),
        {"X-Auth-User-Id": str(PROF_ID)},
        {"X-Auth-Email": PROF_EMAIL},
    ],
)
def test_malformed_headers_are_401(client: TestClient, headers: dict[str, str]) -> None:
    _add_professor(PROF_EMAIL, PROF_ID)
    assert client.get("/api/auth/whoami", headers=headers).status_code == 401
    assert client.get("/api/courses", headers=headers).status_code == 401


def test_header_mode_ignores_the_session_cookie(client: TestClient) -> None:
    user_id = _add_professor(PROF_EMAIL, PROF_ID)
    with get_session_factory()() as session:
        session.add(AccessTokenRow(token="live-session-token", user_id=user_id))
        session.commit()
    client.cookies.set("atsession", "live-session-token")
    assert client.get("/api/auth/me").status_code == 401


def test_professor_by_external_id(client: TestClient) -> None:
    user_id = _add_professor(PROF_EMAIL, PROF_ID)
    _add_course(owner_id=user_id)
    headers = _headers(PROF_ID, PROF_EMAIL, "Prof X")
    who = client.get("/api/auth/whoami", headers=headers)
    assert who.status_code == 200
    assert who.json() == {
        "role": "professor",
        "email": PROF_EMAIL,
        "name": "Prof X",
        "external_id": str(PROF_ID),
    }
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["id"] == str(user_id)
    courses = client.get("/api/courses", headers=headers)
    assert courses.status_code == 200 and len(courses.json()) == 1


def test_pre_granted_email_links_once(client: TestClient) -> None:
    user_id = _add_professor(PROF_EMAIL, None)
    first = client.get("/api/auth/whoami", headers=_headers(PROF_ID, "Prof@UNR.edu"))
    assert first.json()["role"] == "professor"
    with get_session_factory()() as session:
        assert session.get(UserRow, user_id).external_id == PROF_ID  # type: ignore[union-attr]

    # The email changed at the gateway: still the same professor, by id.
    renamed = _headers(PROF_ID, "renamed@unr.edu")
    assert client.get("/api/auth/whoami", headers=renamed).json()["role"] == "professor"
    assert client.get("/api/auth/me", headers=renamed).json()["id"] == str(user_id)

    # Another Keycloak account with the old email does not take it over.
    other = _headers(uuid.uuid4(), PROF_EMAIL)
    assert client.get("/api/auth/whoami", headers=other).json()["role"] == "student"


def test_inactive_pre_granted_account_does_not_link(client: TestClient) -> None:
    with get_session_factory()() as session:
        session.add(
            UserRow(email=PROF_EMAIL, hashed_password="x", is_active=False, is_verified=True)
        )
        session.commit()
    who = client.get("/api/auth/whoami", headers=_headers(PROF_ID, PROF_EMAIL))
    assert who.json()["role"] == "student"


def test_ungranted_user_is_a_student_and_refused_professor_routes(client: TestClient) -> None:
    headers = _headers(uuid.uuid4(), "student1@unr.edu")
    assert client.get("/api/auth/whoami", headers=headers).json()["role"] == "student"
    for path in ("/api/courses", "/api/auth/me"):
        response = client.get(path, headers=headers)
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "not_professor"
    with get_session_factory()() as session:
        # Headers never create an account.
        assert session.scalar(select(func.count()).select_from(UserRow)) == 0


def test_utf8_name_is_decoded(client: TestClient) -> None:
    # The gateway sends UTF-8 bytes; Starlette reads them as Latin-1.
    raw = "José Núñez".encode()
    who = client.get("/api/auth/whoami", headers=_headers(uuid.uuid4(), "jn@unr.edu", raw))
    assert who.json()["name"] == "José Núñez"


def test_decode_header_name_falls_back_to_the_raw_value() -> None:
    assert decode_header_name("JosÃ© NÃºÃ±ez") == "José Núñez"
    assert decode_header_name("Zoë") == "Zoë"  # Latin-1 that is not UTF-8 underneath.
    assert decode_header_name("Plain") == "Plain"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/api/auth/login"),
        ("post", "/api/auth/logout"),
        ("post", "/api/auth/register"),
        ("post", "/api/auth/forgot-password"),
        ("post", "/api/auth/reset-password"),
        ("post", "/api/auth/request-verify-token"),
        ("post", "/api/auth/verify"),
        ("post", "/api/study/{course}/signup"),
        ("post", "/api/study/{course}/login"),
        ("post", "/api/study/{course}/logout"),
        ("post", "/api/study/{course}/password/forgot"),
        ("post", "/api/study/{course}/password/reset"),
    ],
)
def test_password_routes_are_404_in_header_mode(client: TestClient, method: str, path: str) -> None:
    course_id = _add_course()
    response = getattr(client, method)(path.format(course=course_id), json={})
    assert response.status_code == 404


# -- students ------------------------------------------------------------------------------


def test_join_alternates_arms_and_is_idempotent(client: TestClient) -> None:
    course_id = _add_course()
    ana = _headers(uuid.uuid4(), "ana@unr.edu", "Ana")
    ben = _headers(uuid.uuid4(), "ben@unr.edu", "Ben")

    first = client.post(f"/api/study/{course_id}/join", headers=ana)
    assert first.status_code == 201
    body = first.json()
    assert body["arm"] == "static" and body["code"].startswith("P-")
    assert body["username"] == "ana" and body["email"] == "ana@unr.edu"
    assert body["display_name"] == "Ana"

    again = client.post(f"/api/study/{course_id}/join", headers=ana)
    assert again.status_code == 200 and again.json() == body

    second = client.post(f"/api/study/{course_id}/join", headers=ben)
    assert second.status_code == 201 and second.json()["arm"] == "adaptive"
    assert len(_participants(course_id)) == 2


def test_joined_student_uses_the_study_routes_by_header(client: TestClient) -> None:
    course_id = _add_course()
    ana = _headers(uuid.uuid4(), "ana@unr.edu")
    not_joined = client.get(f"/api/study/{course_id}/me", headers=ana)
    assert not_joined.status_code == 401
    assert not_joined.json()["error"]["code"] == "study_login_required"
    assert client.get("/api/study/mine", headers=ana).json() == []

    joined = client.post(f"/api/study/{course_id}/join", headers=ana).json()
    assert client.get(f"/api/study/{course_id}/me", headers=ana).json() == joined
    step = client.put(f"/api/study/{course_id}/steps/consent", headers=ana, json={"done": True})
    assert step.status_code == 200 and step.json()["steps"] == {"consent": True}
    learner = client.post(f"/api/study/{course_id}/learner", headers=ana)
    assert learner.status_code == 200 and learner.json()["student_id"] > 0
    mine = client.get("/api/study/mine", headers=ana).json()
    assert [m["course_id"] for m in mine] == [course_id]
    assert mine[0]["participant"]["code"] == joined["code"]

    # Another gateway user does not see Ana's participant.
    other = _headers(uuid.uuid4(), "ben@unr.edu")
    assert client.get(f"/api/study/{course_id}/me", headers=other).status_code == 401


def test_returning_student_matched_by_id_after_email_change(client: TestClient) -> None:
    course_id = _add_course()
    sid = uuid.uuid4()
    joined = client.post(f"/api/study/{course_id}/join", headers=_headers(sid, "old@unr.edu"))
    renamed = _headers(sid, "new@unr.edu")
    again = client.post(f"/api/study/{course_id}/join", headers=renamed)
    assert again.status_code == 200 and again.json()["code"] == joined.json()["code"]
    assert client.get(f"/api/study/{course_id}/me", headers=renamed).status_code == 200
    assert len(_participants(course_id)) == 1


def test_existing_password_participant_is_linked_not_duplicated(client: TestClient) -> None:
    course_id = _add_course()
    with get_session_factory()() as session:
        row = accounts.register(
            session, course_id, username="ada", email="ada@unr.edu", password="pw-123456"
        )
        session.commit()
        code = row.code
    sid = uuid.uuid4()
    response = client.post(
        f"/api/study/{course_id}/join", headers=_headers(sid, "ADA@unr.edu", "Ada L")
    )
    assert response.status_code == 200
    assert response.json()["code"] == code and response.json()["display_name"] == "Ada L"
    rows = _participants(course_id)
    assert len(rows) == 1 and rows[0].external_id == sid


def test_username_from_netid_is_unique_per_course(client: TestClient) -> None:
    course_id = _add_course()
    with get_session_factory()() as session:
        accounts.register(
            session, course_id, username="ana", email="ana@other.edu", password="pw-123456"
        )
        session.commit()
    joined = client.post(
        f"/api/study/{course_id}/join", headers=_headers(uuid.uuid4(), "ana@unr.edu")
    )
    assert joined.status_code == 201 and joined.json()["username"] == "ana-2"


def test_utf8_name_becomes_the_display_name(client: TestClient) -> None:
    course_id = _add_course()
    raw = "José Núñez".encode()
    joined = client.post(
        f"/api/study/{course_id}/join", headers=_headers(uuid.uuid4(), "jn@unr.edu", raw)
    )
    assert joined.json()["display_name"] == "José Núñez"


def test_profile_sets_the_display_name(client: TestClient) -> None:
    course_id = _add_course()
    ana = _headers(uuid.uuid4(), "ana@unr.edu")
    assert (
        client.put(
            f"/api/study/{course_id}/profile", headers=ana, json={"display_name": "A"}
        ).status_code
        == 401
    )
    client.post(f"/api/study/{course_id}/join", headers=ana)
    updated = client.put(
        f"/api/study/{course_id}/profile", headers=ana, json={"display_name": "  Ana B.  "}
    )
    assert updated.status_code == 200 and updated.json()["display_name"] == "Ana B."
    blank = client.put(f"/api/study/{course_id}/profile", headers=ana, json={"display_name": " "})
    assert blank.status_code == 422
    too_long = client.put(
        f"/api/study/{course_id}/profile", headers=ana, json={"display_name": "x" * 81}
    )
    assert too_long.status_code == 422


def test_join_unknown_course_is_404(client: TestClient) -> None:
    response = client.post("/api/study/999999/join", headers=_headers(uuid.uuid4(), "a@unr.edu"))
    assert response.status_code == 404


# -- grant_professor ---------------------------------------------------------------------------


def test_grant_by_email_links_on_first_login(
    client: TestClient, capsys: pytest.CaptureFixture[str]
) -> None:
    assert grant_professor(["--email", "New.Prof@unr.edu"]) == 0
    assert grant_professor(["--email", "new.prof@unr.edu"]) == 0  # No-op.
    out = capsys.readouterr().out
    assert "already has an account" in out
    with get_session_factory()() as session:
        users = list(session.scalars(select(UserRow)))
    assert len(users) == 1
    user = users[0]
    assert user.email == "new.prof@unr.edu" and user.is_verified and user.is_active
    assert user.external_id is None
    assert user.hashed_password not in out

    sid = uuid.uuid4()
    who = client.get("/api/auth/whoami", headers=_headers(sid, "new.prof@unr.edu"))
    assert who.json()["role"] == "professor"
    with get_session_factory()() as session:
        assert session.get(UserRow, user.id).external_id == sid  # type: ignore[union-attr]


def test_grant_attaches_an_external_id_to_an_existing_account(
    client: TestClient, capsys: pytest.CaptureFixture[str]
) -> None:
    user_id = _add_professor("someone@example.com", None)
    assert grant_professor(["--account", "someone@example.com", "--external-id", str(PROF_ID)]) == 0
    # The gateway email differs from the account's; the id is what matches.
    me = client.get("/api/auth/me", headers=_headers(PROF_ID, PROF_EMAIL))
    assert me.status_code == 200 and me.json()["id"] == str(user_id)

    assert grant_professor(["--account", "missing@example.com", "--external-id", str(PROF_ID)]) == 1
    _add_professor("other@example.com", None)
    assert grant_professor(["--account", "other@example.com", "--external-id", str(PROF_ID)]) == 1
    err = capsys.readouterr().err
    assert "No account for missing@example.com" in err and "already attached" in err


def test_grant_needs_external_id_with_account() -> None:
    with pytest.raises(SystemExit):
        grant_professor(["--account", "someone@example.com"])

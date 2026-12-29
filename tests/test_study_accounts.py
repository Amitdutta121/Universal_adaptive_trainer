"""Study participant accounts (ADR-090): signup draws the arm, login by username or email,
progress follows the account, logout revokes the cookie."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update

from app.config import Settings, get_settings
from app.persistence.database import get_session_factory
from app.persistence.models import (
    CourseRow,
    StudentRow,
    StudyPasswordResetRow,
    StudySessionRow,
)
from app.study import accounts
from tests.conftest import TEST_PROFESSOR_ID

PASSWORD = "study-pass-1"
ADA = {
    "username": "Ada_L",
    "email": "Ada@School.edu",
    "password": PASSWORD,
}


@pytest.fixture
def client(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """Development mode: the study cookie is only sent over plain HTTP there."""
    monkeypatch.setenv("ENVIRONMENT", "development")
    get_settings.cache_clear()
    from app.main import create_app

    with TestClient(create_app(get_settings())) as test_client:
        yield test_client


@pytest.fixture
def course_id(client: TestClient) -> int:
    with get_session_factory()() as session:
        row = CourseRow(name="Intro Python", owner_id=TEST_PROFESSOR_ID)
        session.add(row)
        session.commit()
        return row.id


def _signup(client: TestClient, course_id: int, **overrides: str):
    return client.post(f"/api/study/{course_id}/signup", json={**ADA, **overrides})


def test_signup_assigns_an_arm_and_logs_in(client: TestClient, course_id: int) -> None:
    response = _signup(client, course_id)
    assert response.status_code == 201
    body = response.json()
    # The first participant to sign up gets the non-adaptive arm (ADR-092).
    assert body["arm"] == "static"
    assert body["code"].startswith("P-") and len(body["code"]) == 10
    assert body["username"] == "ada_l" and body["email"] == "ada@school.edu"
    assert body["steps"] == {}
    assert "hashed_password" not in body
    assert client.get(f"/api/study/{course_id}/me").json() == body


def test_arms_alternate_in_sign_up_order(client: TestClient, course_id: int) -> None:
    arms = [
        _signup(client, course_id, username=f"pupil{i}", email=f"pupil{i}@school.edu").json()["arm"]
        for i in range(1, 5)
    ]
    assert arms == ["static", "adaptive", "static", "adaptive"]


def test_duplicate_username_or_email_is_refused(client: TestClient, course_id: int) -> None:
    assert _signup(client, course_id).status_code == 201
    taken = _signup(client, course_id, email="other@school.edu")
    assert taken.status_code == 409
    assert "username" in taken.json()["error"]["message"]
    same_email = _signup(client, course_id, username="someone", email="ADA@school.edu")
    assert same_email.status_code == 409
    assert "email" in same_email.json()["error"]["message"]


@pytest.mark.parametrize(
    "overrides",
    [{"password": "short"}, {"username": "a b"}, {"email": "nope"}],
)
def test_signup_validates_fields(client: TestClient, course_id: int, overrides: dict) -> None:
    assert _signup(client, course_id, **overrides).status_code == 422


def test_login_by_username_or_email_keeps_the_same_arm_and_progress(
    client: TestClient, course_id: int
) -> None:
    signed_up = _signup(client, course_id).json()
    client.put(f"/api/study/{course_id}/steps/consent", json={"done": True})
    assert client.post(f"/api/study/{course_id}/logout").status_code == 204
    assert client.get(f"/api/study/{course_id}/me").status_code == 401

    for login in ("ADA_L", "ada@school.edu"):
        response = client.post(
            f"/api/study/{course_id}/login", json={"login": login, "password": PASSWORD}
        )
        assert response.status_code == 200
        assert response.json()["arm"] == signed_up["arm"]
        assert response.json()["code"] == signed_up["code"]
        assert response.json()["steps"] == {"consent": True}


def test_wrong_password_or_unknown_login_is_the_same_401(
    client: TestClient, course_id: int
) -> None:
    _signup(client, course_id)
    client.post(f"/api/study/{course_id}/logout")
    wrong = client.post(f"/api/study/{course_id}/login", json={"login": "ada_l", "password": "x"})
    unknown = client.post(f"/api/study/{course_id}/login", json={"login": "bob", "password": "x"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"] == unknown.json()["error"]


def test_logout_revokes_a_copied_cookie(client: TestClient, course_id: int) -> None:
    _signup(client, course_id)
    token = client.cookies.get("atstudy")
    client.post(f"/api/study/{course_id}/logout")
    client.cookies.set("atstudy", token)
    assert client.get(f"/api/study/{course_id}/me").status_code == 401


def test_a_login_does_not_reach_another_course(client: TestClient, course_id: int) -> None:
    _signup(client, course_id)
    with get_session_factory()() as session:
        other = CourseRow(name="Other", owner_id=TEST_PROFESSOR_ID)
        session.add(other)
        session.commit()
        other_id = other.id
    assert client.get(f"/api/study/{other_id}/me").status_code == 401
    # Unique per course: the same username can sign up in another study.
    assert _signup(client, other_id).status_code == 201


def test_steps_can_be_set_and_unset(client: TestClient, course_id: int) -> None:
    _signup(client, course_id)
    url = f"/api/study/{course_id}/steps"
    assert client.put(f"{url}/pretest", json={"done": True}).json()["steps"] == {"pretest": True}
    assert client.put(f"{url}/pretest", json={"done": False}).json()["steps"] == {}
    assert client.put(f"{url}/bogus", json={"done": True}).status_code == 422


def test_the_classroom_learner_is_enrolled_once(client: TestClient, course_id: int) -> None:
    code = _signup(client, course_id).json()["code"]
    first = client.post(f"/api/study/{course_id}/learner").json()
    assert client.post(f"/api/study/{course_id}/learner").json() == first
    with get_session_factory()() as session:
        student = session.get(StudentRow, first["student_id"])
        assert student is not None
        assert student.display_name == f"ada_l ({code})"
        assert student.email == "ada@school.edu"


def test_routes_need_a_login(client: TestClient, course_id: int) -> None:
    assert client.get(f"/api/study/{course_id}/me").json()["error"]["code"] == (
        "study_login_required"
    )
    assert client.post(f"/api/study/{course_id}/learner").status_code == 401
    assert client.put(f"/api/study/{course_id}/steps/consent", json={}).status_code == 401


def test_signup_for_a_missing_course_is_404(client: TestClient) -> None:
    assert _signup(client, 999_999).status_code == 404


# -- Password reset and expired-row cleanup (ADR-103) -----------------------------------------


@pytest.fixture
def outbox(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    """Reset emails the study sends, instead of sending them."""
    sent: list[dict] = []
    monkeypatch.setattr(
        accounts,
        "send_study_password_reset_email",
        lambda to, course_id, token: sent.append({"to": to, "course": course_id, "token": token}),
    )
    return sent


def _forgot(client: TestClient, course_id: int, email: str):
    return client.post(f"/api/study/{course_id}/password/forgot", json={"email": email})


def _reset(client: TestClient, course_id: int, token: str, password: str = "new-pass-123"):
    return client.post(
        f"/api/study/{course_id}/password/reset", json={"token": token, "password": password}
    )


def _login(client: TestClient, course_id: int, password: str):
    return client.post(
        f"/api/study/{course_id}/login", json={"login": "ada_l", "password": password}
    )


def test_a_reset_link_sets_a_new_password_and_ends_other_logins(
    client: TestClient, course_id: int, outbox: list[dict]
) -> None:
    signed_up = _signup(client, course_id).json()
    old_cookie = client.cookies.get("atstudy")
    client.cookies.clear()

    assert _forgot(client, course_id, " ADA@school.edu ").status_code == 202
    assert [(mail["to"], mail["course"]) for mail in outbox] == [("ada@school.edu", course_id)]

    reset = _reset(client, course_id, outbox[0]["token"])
    assert reset.status_code == 200
    assert reset.json() == signed_up  # Same participant, arm and progress.
    assert client.get(f"/api/study/{course_id}/me").status_code == 200  # Logged in by the reset.

    assert _login(client, course_id, PASSWORD).status_code == 401
    assert _login(client, course_id, "new-pass-123").status_code == 200
    client.cookies.clear()
    client.cookies.set("atstudy", old_cookie)
    assert client.get(f"/api/study/{course_id}/me").status_code == 401


def test_forgot_password_answers_the_same_for_an_unknown_email(
    client: TestClient, course_id: int, outbox: list[dict]
) -> None:
    _signup(client, course_id)
    unknown = _forgot(client, course_id, "nobody@school.edu")
    known = _forgot(client, course_id, "ada@school.edu")
    assert unknown.status_code == known.status_code == 202
    assert unknown.content == known.content
    assert len(outbox) == 1


def test_a_reset_link_works_once_and_a_newer_one_replaces_it(
    client: TestClient, course_id: int, outbox: list[dict]
) -> None:
    _signup(client, course_id)
    _forgot(client, course_id, "ada@school.edu")
    _forgot(client, course_id, "ada@school.edu")
    first, second = (mail["token"] for mail in outbox)
    assert _reset(client, course_id, first).json()["error"]["code"] == "study_reset_link_invalid"
    assert _reset(client, course_id, second).status_code == 200
    assert _reset(client, course_id, second).status_code == 400
    assert _reset(client, course_id, "made-up").status_code == 400


def test_a_reset_link_expires_and_stays_in_its_course(
    client: TestClient, course_id: int, outbox: list[dict]
) -> None:
    _signup(client, course_id)
    _forgot(client, course_id, "ada@school.edu")
    token = outbox[0]["token"]
    assert _reset(client, course_id + 1, token).status_code == 400
    with get_session_factory()() as session:
        session.execute(
            update(StudyPasswordResetRow).values(expires_at=datetime.now(UTC) - timedelta(1))
        )
        session.commit()
    assert _reset(client, course_id, token).status_code == 400


def test_a_reset_needs_a_valid_new_password(
    client: TestClient, course_id: int, outbox: list[dict]
) -> None:
    _signup(client, course_id)
    _forgot(client, course_id, "ada@school.edu")
    assert _reset(client, course_id, outbox[0]["token"], "short").status_code == 422


def test_expired_logins_and_links_are_deleted_on_the_next_login(
    client: TestClient, course_id: int, outbox: list[dict]
) -> None:
    _signup(client, course_id)
    _forgot(client, course_id, "ada@school.edu")
    past = datetime.now(UTC) - timedelta(days=1)
    with get_session_factory()() as session:
        session.execute(update(StudySessionRow).values(expires_at=past))
        session.execute(update(StudyPasswordResetRow).values(expires_at=past))
        session.commit()
    assert _login(client, course_id, PASSWORD).status_code == 200
    with get_session_factory()() as session:
        assert session.scalar(select(func.count()).select_from(StudyPasswordResetRow)) == 0
        expires = session.scalars(select(StudySessionRow.expires_at)).all()
        assert len(expires) == 1  # Only the login just made.

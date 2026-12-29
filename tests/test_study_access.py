"""ADR-106: study quizzes open only to a participant at that step, no anonymous student requests
in header mode, learners bound to their gateway user, and limits on live questions and runs."""

from __future__ import annotations

import re
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import get_settings
from app.domain.enums import CurriculumStatus
from app.persistence.database import get_session_factory
from app.persistence.models import (
    CourseRow,
    CurriculumVersionRow,
    QuizQuestionRow,
    QuizRow,
    StudentRow,
    StudyResponseRow,
    SubtopicRow,
    TopicRow,
)
from app.study.quizzes import STUDY_QUIZZES
from app.web.routes.api import student_access
from tests.test_header_auth import _headers, client  # noqa: F401 (fixture)

ADA = _headers(uuid.uuid4(), "ada@unr.edu", "Ada")
BOB = _headers(uuid.uuid4(), "bob@unr.edu", "Bob")


@pytest.fixture(autouse=True)
def fresh_limits() -> None:
    student_access._recent.clear()


@pytest.fixture
def quiz(client: TestClient) -> dict:  # noqa: F811
    """A course with one published quiz of one multiple-choice question."""
    with get_session_factory()() as session:
        course = CourseRow(name="Study course")
        session.add(course)
        session.flush()
        version = CurriculumVersionRow(
            course_id=course.id, label="v1", status=CurriculumStatus.APPROVED
        )
        session.add(version)
        session.flush()
        topic = TopicRow(curriculum_version_id=version.id, name="Loops", position=0)
        session.add(topic)
        session.flush()
        subtopic = SubtopicRow(topic_id=topic.id, name="for", position=0)
        session.add(subtopic)
        session.flush()
        row = QuizRow(
            course_id=course.id, curriculum_version_id=version.id, title="Q", status="published"
        )
        question = QuizQuestionRow(
            subtopic_id=subtopic.id,
            position=0,
            question_type="multiple_choice",
            prompt="Pick b",
            content={
                "prompt": "Pick b",
                "options": ["a", "b", "c", "d"],
                "correct_option_index": 1,
                "explanation": "b",
            },
            explanation="b",
        )
        row.questions.append(question)
        session.add(row)
        session.commit()
        return {
            "course": course.id,
            "id": row.id,
            "topic": f"/api/student-quizzes/{row.id}/topics/{topic.id}",
            "answer": f"/api/student-quizzes/{row.id}/questions/{question.id}/answer",
            "run": f"/api/student-quizzes/{row.id}/questions/{question.id}/run",
        }


def _finish(client: TestClient, quiz: dict, *steps: str) -> None:  # noqa: F811
    for step in steps:
        url = f"/api/study/{quiz['course']}/steps/{step}"
        assert client.put(url, json={"done": True}, headers=ADA).status_code == 200


def _responses() -> list[StudyResponseRow]:
    with get_session_factory()() as session:
        return list(session.scalars(select(StudyResponseRow)))


def test_study_quiz_opens_only_to_a_participant_at_that_step(
    client: TestClient,  # noqa: F811
    quiz: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(STUDY_QUIZZES, quiz["course"], {quiz["id"]: "posttest"})

    def statuses() -> set[int]:
        return {
            client.get(quiz["topic"], headers=ADA).status_code,
            client.post(quiz["answer"], json={"answer": "1"}, headers=ADA).status_code,
            client.post(quiz["run"], json={"code": "print(1)"}, headers=ADA).status_code,
        }

    assert statuses() == {401}  # signed in at the gateway, not a participant
    client.post(f"/api/study/{quiz['course']}/join", headers=ADA)
    _finish(client, quiz, "consent", "demographics", "pretest")
    assert statuses() == {422}  # practice is not done
    assert _responses() == []
    _finish(client, quiz, "practice")
    assert client.get(quiz["topic"], headers=ADA).status_code == 200


def test_every_study_answer_is_recorded_for_the_gateway_participant(
    client: TestClient,  # noqa: F811
    quiz: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(STUDY_QUIZZES, quiz["course"], {quiz["id"]: "pretest"})
    client.post(f"/api/study/{quiz['course']}/join", headers=ADA)
    _finish(client, quiz, "consent", "demographics")
    # Exactly what the audit sent to get an unrecorded mark: no study_phase, or a null one.
    first = client.post(quiz["answer"], json={"answer": "0"}, headers=ADA)
    again = client.post(quiz["answer"], json={"answer": "1", "study_phase": None}, headers=ADA)
    assert first.status_code == again.status_code == 200, first.text
    assert again.json()["already_answered"] is True
    # The mark is stored for the export, never shown.
    for shown in (first.json(), again.json()):
        assert shown["score"] is None and shown["correct"] is None
        assert shown["content"] == {} and shown["explanation"] == ""
    (row,) = _responses()
    assert (row.phase, row.answer, row.correct) == ("pretest", "0", False)


def test_static_practice_still_shows_its_feedback(
    client: TestClient,  # noqa: F811
    quiz: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(STUDY_QUIZZES, quiz["course"], {quiz["id"]: "practice"})
    client.post(f"/api/study/{quiz['course']}/join", headers=ADA)
    _finish(client, quiz, "consent", "demographics", "pretest")
    shown = client.post(quiz["answer"], json={"answer": "1"}, headers=ADA).json()
    assert shown["correct"] is True and shown["content"]["correct_option_index"] == 1


def test_an_ordinary_quiz_needs_only_the_gateway_identity(client: TestClient, quiz: dict) -> None:  # noqa: F811
    assert client.post(quiz["answer"], json={"answer": "1"}, headers=ADA).status_code == 200
    assert _responses() == []


def test_no_student_route_is_anonymous_in_header_mode(client: TestClient, quiz: dict) -> None:  # noqa: F811
    new = {"display_name": "bot", "email": "b@example.com"}
    refused = [
        client.post("/api/students", json=new),
        client.post("/api/students/resume", json={"resume_token": "x" * 43, "set_version_id": 1}),
        client.post("/api/training-sessions", json={"student_id": 1, "set_version_id": 1}),
        client.get("/api/training-sessions/1/next"),
        client.get("/api/question-sets/1"),
        client.get(f"/api/student-quizzes/courses/{quiz['course']}"),
        client.get(quiz["topic"]),
        client.post(quiz["answer"], json={"answer": "1"}),
        client.post(quiz["run"], json={"code": "print(6*7)"}),
    ]
    assert [r.status_code for r in refused] == [401] * len(refused)
    with get_session_factory()() as session:
        assert session.scalar(select(StudentRow.id)) is None


def test_a_gateway_user_has_one_learner_and_only_they_can_use_it(client: TestClient) -> None:  # noqa: F811
    def enrol(name: str, headers: dict) -> dict:
        body = {"display_name": name, "email": "someone-else@example.com"}
        response = client.post("/api/students", json=body, headers=headers)
        assert response.status_code == 201, response.text
        return response.json()

    ada = enrol("Ada", ADA)
    assert enrol("Another name", ADA)["id"] == ada["id"]
    assert enrol("Bob", BOB)["id"] != ada["id"]
    with get_session_factory()() as session:
        assert session.get(StudentRow, ada["id"]).email == "ada@unr.edu"
    # Bob with Ada's token is nobody: the run is refused before the set is looked up.
    start = {"student_id": ada["id"], "set_version_id": 999}
    stolen = client.post(
        "/api/training-sessions",
        json=start,
        headers={**BOB, "X-Student-Token": ada["resume_token"]},
    )
    assert "Student" in stolen.json()["error"]["message"]
    own = client.post(
        "/api/training-sessions",
        json=start,
        headers={**ADA, "X-Student-Token": ada["resume_token"]},
    )
    assert "Student" not in own.json()["error"]["message"]


def test_the_study_learner_is_the_participants_and_separate(client: TestClient, quiz: dict) -> None:  # noqa: F811
    client.post(f"/api/study/{quiz['course']}/join", headers=ADA)
    study = client.post(f"/api/study/{quiz['course']}/learner", headers=ADA).json()
    with get_session_factory()() as session:
        learner = session.get(StudentRow, study["student_id"])
        assert str(learner.external_id) == ADA["X-Auth-User-Id"]
    body = {"display_name": "Ada", "email": "ada@unr.edu"}
    ordinary = client.post("/api/students", json=body, headers=ADA).json()
    assert ordinary["id"] != study["student_id"]


def test_a_learner_from_before_is_claimed_by_the_first_user_with_its_token(
    client: TestClient,  # noqa: F811
) -> None:
    with get_session_factory()() as session:
        old = StudentRow(display_name="Old", email="old@example.com")
        session.add(old)
        session.commit()
        body = {"resume_token": old.resume_token, "set_version_id": 999}
    missing_set = client.post("/api/students/resume", json=body, headers=ADA).json()["error"]
    assert "token" not in missing_set["message"]
    refused = client.post("/api/students/resume", json=body, headers=BOB).json()["error"]
    assert "token" in refused["message"]


def test_answers_and_runs_are_limited_per_user(
    client: TestClient,  # noqa: F811
    quiz: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("STUDENT_RUNS_PER_MINUTE", "2")
    get_settings.cache_clear()
    codes = [
        client.post(quiz["answer"], json={"answer": "1"}, headers=ADA).status_code for _ in range(3)
    ]
    assert codes == [200, 200, 429]
    assert client.post(quiz["answer"], json={"answer": "1"}, headers=BOB).status_code == 200


def test_study_quiz_ids_match_the_frontend() -> None:
    config = Path("frontend/src/app/students/study/study-config.ts").read_text(encoding="utf-8")
    ids = {
        name: int(re.search(rf"{name}: (\d+),", config)[1])  # type: ignore[index]
        for name in ("pretestQuizId", "posttestQuizId", "staticQuizId")
    }
    course = int(re.search(r"STUDIES.*?\{\s*(\d+): \{", config, re.S)[1])  # type: ignore[index]
    assert {
        course: {
            ids["pretestQuizId"]: "pretest",
            ids["posttestQuizId"]: "posttest",
            ids["staticQuizId"]: "practice",
        }
    } == STUDY_QUIZZES

"""What the learning study records (ADR-091): quiz answers per participant, step completion times,
and the pseudonymised research exports."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth.backend import current_active_user
from app.config import Settings, get_settings
from app.domain.enums import Difficulty, QuestionStatus
from app.persistence.database import get_session_factory
from app.persistence.models import (
    CourseRow,
    QuestionRow,
    StudentAttemptRow,
    TrainingSessionRow,
    TutorialBlockRow,
    TutorialBlockViewRow,
)
from app.study.quizzes import STUDY_QUIZZES
from app.tutorials.schema import GuidanceLevel, TutorialRenderer
from tests.conftest import _TEST_USER
from tests.test_quizzes import _create, _headers, _question, course  # noqa: F401 (fixture)

PASSWORD = "study-pass-1"


@pytest.fixture
def client(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """Development mode (the study cookie is plain-HTTP only there), logged in as a professor."""
    monkeypatch.setenv("ENVIRONMENT", "development")
    get_settings.cache_clear()
    from app.main import create_app

    app = create_app(get_settings())
    app.dependency_overrides[current_active_user] = lambda: _TEST_USER
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def quiz(client: TestClient, course: dict) -> dict:  # noqa: F811
    """A published one-topic quiz of two multiple-choice questions (correct answer: "1")."""
    subtopic = course["subtopics"][0]
    created = _create(client, course, [_question(subtopic, 0), _question(subtopic, 1)])
    client.post(f"/api/quizzes/{created['id']}/publish", headers=_headers(course))
    topic = client.get(f"/api/student-quizzes/{created['id']}").json()["topics"][0]
    served = client.get(f"/api/student-quizzes/{created['id']}/topics/{topic['id']}").json()
    return {"id": created["id"], "questions": [q["id"] for q in served["questions"]]}


@pytest.fixture
def study_quiz(monkeypatch: pytest.MonkeyPatch, course: dict, quiz: dict):  # noqa: F811
    """Make ``quiz`` a step of the course's study: ``study_quiz("pretest")``."""

    def set_phase(phase: str) -> None:
        monkeypatch.setitem(STUDY_QUIZZES, course["id"], {quiz["id"]: phase})

    return set_phase


def _finish_steps(client: TestClient, course_id: int, *steps: str) -> None:
    for step in steps:
        done = client.put(f"/api/study/{course_id}/steps/{step}", json={"done": True})
        assert done.status_code == 200, done.text


def _signup(client: TestClient, course_id: int, username: str = "ada_l") -> dict:
    response = client.post(
        f"/api/study/{course_id}/signup",
        json={"username": username, "email": f"{username}@school.edu", "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _answer(client: TestClient, quiz: dict, index: int, answer: str):
    return client.post(
        f"/api/student-quizzes/{quiz['id']}/questions/{quiz['questions'][index]}/answer",
        json={"answer": answer},
    )


def _export(client: TestClient, course_id: int, name: str) -> list[dict]:
    response = client.get(f"/api/courses/{course_id}/study/{name}.csv")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    return list(csv.DictReader(io.StringIO(response.text)))


def test_each_study_question_is_answered_once(
    client: TestClient,
    course: dict,  # noqa: F811
    quiz: dict,
    study_quiz,
) -> None:
    study_quiz("pretest")
    participant = _signup(client, course["id"])
    _finish_steps(client, course["id"], "consent", "demographics")
    first = _answer(client, quiz, 0, "0").json()
    assert first["correct"] is None and first["already_answered"] is False
    # A second answer is not stored: the first one stands and comes back with its mark.
    again = _answer(client, quiz, 0, "1").json()
    assert again["already_answered"] is True
    assert again["recorded_answer"] == "0" and again["correct"] is None
    _answer(client, quiz, 1, "1")

    rows = _export(client, course["id"], "responses")
    assert [(r["quiz_question_id"], r["answer"], r["correct"]) for r in rows] == [
        (str(quiz["questions"][0]), "0", "0"),
        (str(quiz["questions"][1]), "1", "1"),
    ]
    assert "attempt" not in rows[0]
    first_row = rows[0]
    assert first_row["participant_code"] == participant["code"]
    assert first_row["arm"] == participant["arm"]
    assert first_row["phase"] == "pretest"
    assert first_row["quiz_title"] == "Week 1"
    assert first_row["question_type"] == "multiple_choice"
    assert first_row["subtopic_id"] == str(course["subtopics"][0])
    assert first_row["score"] == "0.0"
    assert first_row["answered_at"].endswith("+00:00")


def test_a_study_answer_records_when_the_question_was_shown(
    client: TestClient,
    course: dict,  # noqa: F811
    quiz: dict,
    study_quiz,
) -> None:
    study_quiz("practice")
    _signup(client, course["id"])
    _finish_steps(client, course["id"], "consent", "demographics", "pretest")
    body = {"answer": "1", "seconds_on_question": 12.5}
    client.post(
        f"/api/student-quizzes/{quiz['id']}/questions/{quiz['questions'][0]}/answer", json=body
    )
    # A page that does not report the time leaves it blank rather than guessing.
    _answer(client, quiz, 1, "1")

    timed, untimed = _export(client, course["id"], "responses")
    assert timed["shown_at"].endswith("+00:00")
    assert float(timed["seconds_on_question"]) == pytest.approx(12.5, abs=0.01)
    assert untimed["shown_at"] == "" and untimed["seconds_on_question"] == ""


def test_tutorial_views_export_lists_the_adaptive_feedback_shown(
    client: TestClient,
    course: dict,  # noqa: F811
) -> None:
    participant = _signup(client, course["id"])
    learner = client.post(f"/api/study/{course['id']}/learner").json()
    with get_session_factory()() as session:
        run = TrainingSessionRow(student_id=learner["student_id"])
        session.add(run)
        session.flush()
        attempt = StudentAttemptRow(
            session_id=run.id,
            student_id=learner["student_id"],
            question_id=_a_question_id(session, course),
            ordinal=1,
            requested_difficulty=Difficulty.EASY,
            served_difficulty=Difficulty.EASY,
            answer="x",
            score=0.0,
        )
        block = TutorialBlockRow(
            subtopic_id=course["subtopics"][0],
            recipe_id="exp.worked_step_labels",
            guidance_level=GuidanceLevel.CUE,
            renderer=TutorialRenderer.MARKDOWN,
            payload={"markdown": "Worked example"},
            chunk_ids=["chunk-1"],
        )
        session.add_all([attempt, block])
        session.flush()
        session.add(
            TutorialBlockViewRow(
                attempt_id=attempt.id,
                session_id=run.id,
                block_id=block.id,
                recipe_id=block.recipe_id,
                subtopic_id=block.subtopic_id,
                moment="after",
            )
        )
        session.commit()

    (row,) = _export(client, course["id"], "tutorial-views")
    assert row["participant_code"] == participant["code"]
    assert (row["moment"], row["recipe_id"]) == ("after", "exp.worked_step_labels")
    assert row["shown_at"].endswith("+00:00") and row["next_correct"] == ""
    assert "ada_l" not in row.values()


def test_a_study_answer_needs_a_study_login(
    client: TestClient,
    course: dict,  # noqa: F811
    quiz: dict,
    study_quiz,
) -> None:
    # The plain quiz link stays anonymous and records nothing.
    assert _answer(client, quiz, 0, "1").status_code == 200
    study_quiz("posttest")
    refused = _answer(client, quiz, 0, "1")
    assert refused.status_code == 401
    assert refused.json()["error"]["code"] == "study_login_required"
    _signup(client, course["id"])
    assert _export(client, course["id"], "responses") == []


def test_participants_export_has_step_times_and_no_identifiers(
    client: TestClient,
    course: dict,  # noqa: F811
) -> None:
    participant = _signup(client, course["id"])
    client.put(f"/api/study/{course['id']}/steps/consent", json={"done": True})
    client.put(f"/api/study/{course['id']}/steps/pretest", json={"done": True})
    first_time = _export(client, course["id"], "participants")[0]["consent_completed_at"]
    # Marking a step again keeps the first completion time.
    client.put(f"/api/study/{course['id']}/steps/consent", json={"done": True})

    response = client.get(f"/api/courses/{course['id']}/study/participants.csv")
    assert "ada_l" not in response.text and "school.edu" not in response.text
    (row,) = _export(client, course["id"], "participants")
    assert row["participant_code"] == participant["code"]
    assert row["arm"] == participant["arm"]
    assert row["signed_up_at"]
    assert row["consent_completed_at"] == first_time != ""
    assert row["pretest_completed_at"]
    assert row["posttest_completed_at"] == "" and row["survey_completed_at"] == ""
    assert row["demographics_completed_at"] == ""


def test_adaptive_practice_export_follows_the_participants_learner(
    client: TestClient,
    course: dict,  # noqa: F811
    quiz: dict,
) -> None:
    participant = _signup(client, course["id"])
    learner = client.post(f"/api/study/{course['id']}/learner").json()
    with get_session_factory()() as session:
        run = TrainingSessionRow(student_id=learner["student_id"])
        session.add(run)
        session.flush()
        question_id = _a_question_id(session, course)
        session.add(
            StudentAttemptRow(
                session_id=run.id,
                student_id=learner["student_id"],
                question_id=question_id,
                ordinal=1,
                requested_difficulty=Difficulty.EASY,
                served_difficulty=Difficulty.EASY,
                answer="x",
                score=50.0,
                mastery_before=0.2,
                mastery_after=0.35,
            )
        )
        session.commit()

    (row,) = _export(client, course["id"], "adaptive-practice")
    assert row["participant_code"] == participant["code"]
    assert row["served_difficulty"] == "easy"
    assert (row["score"], row["mastery_before"], row["mastery_after"]) == ("50.0", "0.2", "0.35")
    assert "ada_l" not in row.values()


def _a_question_id(session: Session, course: dict) -> int:  # noqa: F811
    """A bank question on the course syllabus, for an attempt to point at."""
    question = QuestionRow(
        prompt="Write a loop.",
        curriculum_version_id=course["version"],
        difficulty=Difficulty.EASY,
        status=QuestionStatus.APPROVED,
        generator_name="base",
        generator_version="1",
    )
    session.add(question)
    session.flush()
    return question.id


def test_exports_are_the_course_owners_only(
    client: TestClient,
    course: dict,  # noqa: F811
) -> None:
    with get_session_factory()() as session:
        other = CourseRow(name="Someone else's", owner_id=None)
        session.add(other)
        session.commit()
        other_id = other.id
    for name in ("participants", "responses", "adaptive-practice"):
        assert client.get(f"/api/courses/{other_id}/study/{name}.csv").status_code == 404

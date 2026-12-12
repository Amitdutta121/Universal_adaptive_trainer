"""Learn one topic (ADR-085): a focused adaptive run of at most ten questions."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.adaptive.service import FOCUS_QUESTION_LIMIT
from app.domain.enums import CurriculumStatus, Difficulty, QuestionStatus, QuestionType
from app.persistence.database import get_session_factory
from app.persistence.models import (
    CurriculumVersionRow,
    QuestionRow,
    QuestionSubtopicRow,
    SubtopicRow,
    TopicRow,
    TrainingSessionRow,
)
from app.persistence.repositories import QuestionSetRepository


@pytest.fixture
def classroom(client: TestClient) -> dict:
    """Two topics in order, each with two subtopics of one question; auto mode starts on topic 1."""
    with get_session_factory()() as session:
        version = CurriculumVersionRow(
            label="Intro", status=CurriculumStatus.APPROVED, approved_at=datetime.now(UTC)
        )
        session.add(version)
        session.flush()
        topics, questions = [], []
        for position, name in enumerate(["Variables", "Conditionals"]):
            topic = TopicRow(curriculum_version_id=version.id, name=name, position=position)
            session.add(topic)
            session.flush()
            topics.append(topic.id)
            for sub_position, label in enumerate(["basics", "patterns"]):
                sub = SubtopicRow(topic_id=topic.id, name=f"{name} {label}", position=sub_position)
                session.add(sub)
                session.flush()
                row = QuestionRow(
                    prompt=f"{name}?",
                    curriculum_version_id=version.id,
                    topic_id=topic.id,
                    question_type=QuestionType.TRUE_FALSE,
                    difficulty=Difficulty.EASY,
                    status=QuestionStatus.APPROVED,
                    content={"prompt": f"{name}?", "correct_answer": True, "explanation": "x"},
                    generator_name="base",
                    generator_version="1",
                )
                session.add(row)
                session.flush()
                session.add(QuestionSubtopicRow(question_id=row.id, subtopic_id=sub.id))
                questions.append(row.id)
        frozen = QuestionSetRepository(session).create(
            label="Week 1", question_ids=questions, curriculum_version_id=version.id
        )
        other = TopicRow(
            curriculum_version=CurriculumVersionRow(label="Other"), name="Other", position=0
        )
        session.add(other)
        session.commit()
        set_id, other_id = frozen.id, other.id

    learner = client.post(
        "/api/students", json={"display_name": "Ada", "email": "ada@example.edu"}
    ).json()
    return {
        "set": set_id,
        "topics": topics,
        "other": other_id,
        "student": learner["id"],
        "headers": {"X-Student-Token": learner["resume_token"]},
    }


def _start(client: TestClient, classroom: dict, focus: int | None):
    body = {"student_id": classroom["student"], "set_version_id": classroom["set"]}
    if focus is not None:
        body["focus_topic_id"] = focus
    return client.post("/api/training-sessions", json=body, headers=classroom["headers"])


def test_learn_serves_only_its_topic_and_ends_after_ten_questions(
    client: TestClient, classroom: dict
) -> None:
    focus = classroom["topics"][1]  # the second topic, which auto mode would not start on
    started = _start(client, classroom, focus)
    assert started.status_code == 201, started.text
    run = started.json()
    assert run["focus_topic_id"] == focus
    assert run["focus_topic_name"] == "Conditionals"
    assert run["question_limit"] == FOCUS_QUESTION_LIMIT == 10

    seen = set()
    for _ in range(FOCUS_QUESTION_LIMIT):
        served = client.get(
            f"/api/training-sessions/{run['id']}/next", headers=classroom["headers"]
        )
        assert served.status_code == 200, served.text
        assert served.json()["subtopic_name"].startswith("Conditionals ")
        seen.add(served.json()["subtopic_name"])
        answered = client.post(
            f"/api/attempts/{served.json()['attempt_id']}/answer",
            json={"answer": "true"},
            headers=classroom["headers"],
        )
        assert answered.status_code == 200, answered.text

    # The engine moves between the topic's subtopics; the learner never picks one.
    assert seen == {"Conditionals basics", "Conditionals patterns"}

    done = client.get(f"/api/training-sessions/{run['id']}/next", headers=classroom["headers"])
    assert done.status_code == 409
    assert done.json()["error"]["code"] == "focus_completed"
    with get_session_factory()() as session:
        assert session.get(TrainingSessionRow, run["id"]).ended_at is not None

    # The run is over, so the learner can start auto mode next; it begins on the first topic.
    auto = _start(client, classroom, None).json()
    assert auto["question_limit"] is None
    first = client.get(f"/api/training-sessions/{auto['id']}/next", headers=classroom["headers"])
    assert first.json()["subtopic_name"].startswith("Variables ")


def test_a_focused_run_can_be_ended_early(client: TestClient, classroom: dict) -> None:
    run = _start(client, classroom, classroom["topics"][0]).json()
    client.get(f"/api/training-sessions/{run['id']}/next", headers=classroom["headers"])
    ended = client.post(f"/api/training-sessions/{run['id']}/end", headers=classroom["headers"])
    assert ended.status_code == 200
    assert ended.json()["ended_at"] is not None


def test_learn_refuses_a_topic_from_another_syllabus(client: TestClient, classroom: dict) -> None:
    assert _start(client, classroom, classroom["other"]).status_code == 404


def test_the_syllabus_lists_topics_only_with_the_learners_mastery(
    client: TestClient, classroom: dict
) -> None:
    anonymous = client.get(f"/api/question-sets/{classroom['set']}/syllabus").json()
    assert anonymous["question_limit"] == 10
    assert [t["name"] for t in anonymous["topics"]] == ["Variables", "Conditionals"]
    assert anonymous["topics"][0] == {
        "id": classroom["topics"][0],
        "name": "Variables",
        "question_count": 2,
        "available": True,
        "mastery": None,
    }

    run = _start(client, classroom, classroom["topics"][0]).json()
    served = client.get(f"/api/training-sessions/{run['id']}/next", headers=classroom["headers"])
    client.post(
        f"/api/attempts/{served.json()['attempt_id']}/answer",
        json={"answer": "true"},
        headers=classroom["headers"],
    )
    mine = client.get(
        f"/api/question-sets/{classroom['set']}/syllabus", headers=classroom["headers"]
    ).json()
    assert mine["topics"][0]["mastery"] is not None
    assert mine["topics"][1]["mastery"] is None

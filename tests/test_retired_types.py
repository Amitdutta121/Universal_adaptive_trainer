"""Retired question types (ADR-087): ``RETIRED_QUESTION_TYPES=coding`` takes writing code from a
blank editor out of setup, generation and serving, and keeps the types that start from code."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.adaptive.service import is_servable
from app.assessment import catalog
from app.assessment.blueprints import is_retired, offerable_blueprints
from app.config import Settings, get_settings
from app.domain.enums import QuestionStatus
from app.subjects.profile import profile_for
from tests.test_quizzes import _create, _headers, _question, _typed, course  # noqa: F401


@pytest.fixture
def coding_retired(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """After ``settings``, which pins the suite's own ``RETIRED_QUESTION_TYPES=`` (none)."""
    del settings
    monkeypatch.setenv("RETIRED_QUESTION_TYPES", "coding")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_the_default_retires_coding_only() -> None:
    assert Settings.model_fields["retired_question_types"].default == ["coding"]


@pytest.mark.usefixtures("coding_retired")
def test_coding_is_not_offered_but_the_starter_code_types_are() -> None:
    assert not catalog.is_offerable("coding")
    for type_id in ("code_completion", "debugging", "parsons", "output_prediction"):
        assert catalog.is_offerable(type_id), type_id
    assert "coding" not in catalog.default_types_for("intro_python")
    offered = {blueprint.id for blueprint in offerable_blueprints()}
    assert "code_writing" not in offered
    assert {"code_completion", "code_debugging"} <= offered


@pytest.mark.usefixtures("coding_retired")
def test_a_course_that_stored_coding_no_longer_generates_it() -> None:
    stored = SimpleNamespace(
        id=1,
        name="Intro",
        owner_id=1,
        subject="intro_python",
        question_types=["multiple_choice", "code_completion", "coding"],
        allowed_blueprints=["text_mcq", "code_writing", "code_completion"],
    )
    profile = profile_for(stored)
    assert profile.question_types == ("multiple_choice", "code_completion")
    assert profile.allowed_blueprints == ("text_mcq", "code_completion")
    assert is_retired("code_writing") and not is_retired("code_completion")


@pytest.mark.usefixtures("coding_retired")
def test_the_adaptive_classroom_never_serves_a_coding_question() -> None:
    def question(question_type: str) -> SimpleNamespace:
        return SimpleNamespace(
            question_type=question_type, status=QuestionStatus.APPROVED, live_generated=False
        )

    assert not is_servable(question("coding"))
    assert is_servable(question("code_completion"))


def test_a_published_quiz_hides_its_coding_questions_from_students(
    client: TestClient,
    course: dict,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sub = course["subtopics"][2]
    quiz = _create(
        client,
        course,
        [
            _question(sub),
            _typed(
                sub,
                "coding",
                prompt="Write double(x) that returns twice x.",
                reference_solution="def double(x):\n    return 2 * x",
                tests=[{"assert": "assert double(2) == 4"}],
                explanation="Multiply by two.",
            ),
        ],
    )
    coding_id = next(q["id"] for q in quiz["questions"] if q["question_type"] == "coding")
    client.post(f"/api/quizzes/{quiz['id']}/publish", headers=_headers(course))

    monkeypatch.setenv("RETIRED_QUESTION_TYPES", "coding")
    get_settings.cache_clear()
    try:
        overview = client.get(f"/api/student-quizzes/{quiz['id']}").json()
        assert overview["question_count"] == 1
        functions = overview["topics"][1]
        assert functions["question_count"] == 1
        served = client.get(f"/api/student-quizzes/{quiz['id']}/topics/{functions['id']}").json()
        assert [q["question_type"] for q in served["questions"]] == ["multiple_choice"]
        answer = client.post(
            f"/api/student-quizzes/{quiz['id']}/questions/{coding_id}/answer",
            json={"answer": "def double(x):\n    return x + x"},
        )
        assert answer.status_code == 404
        # The professor still sees it: nothing is deleted.
        detail = client.get(f"/api/quizzes/{quiz['id']}", headers=_headers(course)).json()
        assert len(detail["questions"]) == 2
    finally:
        get_settings.cache_clear()


@pytest.mark.usefixtures("coding_retired")
def test_the_assistant_and_the_api_cannot_write_a_coding_quiz_question(
    client: TestClient,
    course: dict,  # noqa: F811
) -> None:
    sub = course["subtopics"][2]
    coding = _typed(
        sub,
        "coding",
        prompt="Write double(x) that returns twice x.",
        reference_solution="def double(x):\n    return 2 * x",
        tests=[{"assert": "assert double(2) == 4"}],
        explanation="Multiply by two.",
    )
    from_blank = {
        "subtopic_id": sub,
        "blueprint_id": "code_writing",
        "content": dict(coding["content"]),
    }
    for question in (coding, from_blank):
        response = client.post(
            "/api/quizzes",
            json={
                "curriculum_version_id": course["version"],
                "title": "W",
                "questions": [question],
            },
            headers=_headers(course),
        )
        assert response.status_code == 422, response.text

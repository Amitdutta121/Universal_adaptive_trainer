"""Static quizzes (ADR-084, ADR-086): professor CRUD and publish, the anonymous student link,
every question type through its own grader, and the course assistant."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from pydantic_ai import DeferredToolRequests

from app.agent.tools import PublishedQuiz, SavedQuiz, toolset
from app.domain.enums import CurriculumStatus
from app.persistence.database import get_session_factory
from app.persistence.models import (
    CourseRow,
    CurriculumVersionRow,
    QuizQuestionRow,
    SubtopicRow,
    TopicRow,
)
from app.quizzes.questions import student_question
from tests.agent_support import result_of, run
from tests.conftest import TEST_PROFESSOR_ID

FENCE = "`" * 3


@pytest.fixture
def course(client: TestClient) -> dict:
    """A course with an approved syllabus (two topics, three subtopics) and a proposed one."""
    with get_session_factory()() as session:
        row = CourseRow(name="Intro Python", owner_id=TEST_PROFESSOR_ID)
        session.add(row)
        session.flush()
        version = CurriculumVersionRow(
            course_id=row.id,
            label="Syllabus v1",
            status=CurriculumStatus.APPROVED,
            approved_at=datetime.now(UTC),
        )
        proposed = CurriculumVersionRow(course_id=row.id, label="Draft", status="proposed")
        session.add_all([version, proposed])
        session.flush()
        subtopics = []
        for t_index, (topic_name, names) in enumerate(
            [("Loops", ["for loops", "while loops"]), ("Functions", ["Arguments"])]
        ):
            topic = TopicRow(curriculum_version_id=version.id, name=topic_name, position=t_index)
            session.add(topic)
            session.flush()
            for s_index, name in enumerate(names):
                sub = SubtopicRow(topic_id=topic.id, name=name, position=s_index)
                session.add(sub)
                session.flush()
                subtopics.append(sub.id)
        session.commit()
        return {
            "id": row.id,
            "version": version.id,
            "proposed": proposed.id,
            "subtopics": subtopics,
        }


def _typed(subtopic_id: int, question_type: str, **content) -> dict:
    """A question in the API's shape: its type and that type's content."""
    return {"subtopic_id": subtopic_id, "question_type": question_type, "content": content}


def _question(subtopic_id: int, n: int = 0, correct: int = 1, prompt: str | None = None) -> dict:
    return _typed(
        subtopic_id,
        "multiple_choice",
        prompt=prompt or f"Question {n}: what does `range(3)` yield?",
        options=["1, 2, 3", "0, 1, 2", "0, 1, 2, 3"],
        correct_option_index=correct,
        explanation="range stops before its end.",
    )


def _flat(question: dict) -> dict:
    """The agent's shape: the type's fields beside the subtopic and the type."""
    return {
        "question_type": question["question_type"],
        "subtopic_id": question["subtopic_id"],
        **question["content"],
    }


def _headers(course: dict) -> dict:
    return {"X-Course-Id": str(course["id"])}


def _create(client: TestClient, course: dict, questions: list[dict]) -> dict:
    response = client.post(
        "/api/quizzes",
        json={
            "curriculum_version_id": course["version"],
            "title": "Week 1",
            "questions": questions,
        },
        headers=_headers(course),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_a_quiz_lifecycle_create_edit_publish_and_delete(client: TestClient, course: dict) -> None:
    subs = course["subtopics"]
    quiz = _create(
        client, course, [_question(subs[0], 0), _question(subs[0], 1), _question(subs[2])]
    )
    assert quiz["status"] == "draft"
    assert quiz["question_count"] == 3
    assert quiz["subtopic_count"] == 2
    assert [t["name"] for t in quiz["topics"]] == ["Loops", "Functions"]
    assert [q["position"] for q in quiz["questions"] if q["subtopic_id"] == subs[0]] == [0, 1]

    qid = quiz["questions"][0]["id"]
    edited = client.put(
        f"/api/quizzes/{quiz['id']}/questions/{qid}",
        json=_question(subs[1], correct=2, prompt="Edited"),
        headers=_headers(course),
    ).json()
    moved = next(q for q in edited["questions"] if q["id"] == qid)
    assert (moved["prompt"], moved["subtopic_id"]) == ("Edited", subs[1])
    assert moved["question_type"] == "multiple_choice"
    assert moved["content"]["correct_option_index"] == 2

    renamed = client.patch(
        f"/api/quizzes/{quiz['id']}", json={"title": "Week one"}, headers=_headers(course)
    ).json()
    assert renamed["title"] == "Week one"

    after_delete = client.delete(
        f"/api/quizzes/{quiz['id']}/questions/{qid}", headers=_headers(course)
    ).json()
    assert after_delete["question_count"] == 2

    published = client.post(f"/api/quizzes/{quiz['id']}/publish", headers=_headers(course)).json()
    assert published["status"] == "published"
    assert published["published_at"] is not None

    listing = client.get("/api/quizzes", headers=_headers(course)).json()["quizzes"]
    assert [(q["title"], q["status"]) for q in listing] == [("Week one", "published")]

    assert client.delete(f"/api/quizzes/{quiz['id']}", headers=_headers(course)).status_code == 204
    assert client.get("/api/quizzes", headers=_headers(course)).json()["quizzes"] == []


def test_invalid_questions_and_syllabi_are_refused(client: TestClient, course: dict) -> None:
    subs = course["subtopics"]
    mc = _question(subs[0])["content"]
    bad = [
        _typed(subs[0], "multiple_choice", **{**mc, "correct_option_index": 3}),
        _typed(subs[0], "multiple_choice", **{**mc, "options": ["only one"]}),
        _typed(subs[0], "multiple_choice", **{**mc, "explanation": "  "}),
        # Not one of this course's types (an Intro Python course).
        _typed(subs[0], "numeric_response", prompt="g?", value=9.8, unit="m/s^2", explanation="x"),
        # Its expected output is not what the code prints: the type's own check refuses it.
        _typed(
            subs[0],
            "output_prediction",
            prompt="What is printed?",
            code="print(1 + 1)",
            expected_output="3",
            explanation="1 + 1 is 2.",
        ),
    ]
    for question in bad:
        response = client.post(
            "/api/quizzes",
            json={
                "curriculum_version_id": course["version"],
                "title": "x",
                "questions": [question],
            },
            headers=_headers(course),
        )
        assert response.status_code == 422, (question, response.text)

    on_proposed = client.post(
        "/api/quizzes",
        json={"curriculum_version_id": course["proposed"], "title": "x"},
        headers=_headers(course),
    )
    assert on_proposed.status_code == 422
    unknown_subtopic = client.post(
        "/api/quizzes",
        json={
            "curriculum_version_id": course["version"],
            "title": "x",
            "questions": [_question(999_999)],
        },
        headers=_headers(course),
    )
    assert unknown_subtopic.status_code == 422

    empty = _create(client, course, [])
    refused = client.post(f"/api/quizzes/{empty['id']}/publish", headers=_headers(course))
    assert refused.status_code == 422


def test_students_see_only_published_quizzes_and_no_answer_key_before_answering(
    client: TestClient, course: dict
) -> None:
    subs = course["subtopics"]
    draft = _create(client, course, [_question(subs[0])])
    live = _create(client, course, [_question(subs[0], 0), _question(subs[0], 1, correct=0)])
    client.post(f"/api/quizzes/{live['id']}/publish", headers=_headers(course))

    listing = client.get(f"/api/student-quizzes/courses/{course['id']}").json()
    assert listing["course_name"] == "Intro Python"
    assert [q["id"] for q in listing["quizzes"]] == [live["id"]]
    assert client.get(f"/api/student-quizzes/{draft['id']}").status_code == 404

    quiz = client.get(f"/api/student-quizzes/{live['id']}").json()
    counts = {s["name"]: s["question_count"] for t in quiz["topics"] for s in t["subtopics"]}
    assert counts == {"for loops": 2, "while loops": 0, "Arguments": 0}

    # Learn is per topic: Loops's two subtopics' questions come together.
    loops = quiz["topics"][0]
    assert loops["question_count"] == 2
    learn = client.get(f"/api/student-quizzes/{live['id']}/topics/{loops['id']}").json()
    assert learn["topic_name"] == "Loops"
    assert len(learn["questions"]) == 2
    first_question = learn["questions"][0]
    assert first_question["question_type"] == "multiple_choice"
    assert first_question["options"] == ["1, 2, 3", "0, 1, 2", "0, 1, 2, 3"]
    assert "content" not in first_question
    assert "explanation" not in first_question

    url = f"/api/student-quizzes/{live['id']}/questions/{first_question['id']}/answer"
    right = client.post(url, json={"answer": "1"}).json()
    wrong = client.post(url, json={"answer": "0"}).json()
    assert (right["correct"], right["score"]) == (True, 100)
    assert right["explanation"] == "range stops before its end."
    assert right["content"]["correct_option_index"] == 1
    assert (wrong["correct"], wrong["score"]) == (False, 0)

    client.post(f"/api/quizzes/{live['id']}/unpublish", headers=_headers(course))
    assert client.get(f"/api/student-quizzes/{live['id']}").status_code == 404


def test_every_type_is_served_without_its_key_and_marked_by_its_own_grader(
    client: TestClient, course: dict
) -> None:
    """True/false, output prediction, Parsons and coding: the bank's types, statically."""
    sub = course["subtopics"][2]  # Functions -> Arguments
    questions = [
        _typed(
            sub,
            "true_false",
            prompt="Arguments are matched to parameters by position by default.",
            correct_answer=True,
            explanation="Positional arguments bind left to right.",
        ),
        _typed(
            sub,
            "output_prediction",
            prompt="What is printed?",
            code="def add(a, b=2):\n    return a + b\nprint(add(3))",
            expected_output="5",
            explanation="b defaults to 2.",
        ),
        _typed(
            sub,
            "parsons",
            prompt="Order the lines to define and call greet.",
            blocks=[
                {"id": "a", "text": "def greet(name):", "indent": 0},
                {"id": "b", "text": "return 'hi ' + name", "indent": 1},
                {"id": "c", "text": "print(greet('ada'))", "indent": 0},
            ],
            correct_order=["a", "b", "c"],
            explanation="Define before calling.",
        ),
        _typed(
            sub,
            "coding",
            prompt="Write double(x) that returns twice x.",
            reference_solution="def double(x):\n    return 2 * x",
            tests=[{"assert": "assert double(2) == 4"}, {"assert": "assert double(0) == 0"}],
            explanation="Multiply by two.",
        ),
    ]
    quiz = _create(client, course, questions)
    assert [q["question_type"] for q in quiz["questions"]] == [
        "true_false",
        "output_prediction",
        "parsons",
        "coding",
    ]
    client.post(f"/api/quizzes/{quiz['id']}/publish", headers=_headers(course))
    functions = client.get(f"/api/student-quizzes/{quiz['id']}").json()["topics"][1]
    served = client.get(f"/api/student-quizzes/{quiz['id']}/topics/{functions['id']}").json()
    by_type = {q["question_type"]: q for q in served["questions"]}
    assert by_type["output_prediction"]["code"].startswith("def add")
    assert "expected_output" not in by_type["output_prediction"]
    assert {b["id"] for b in by_type["parsons"]["blocks"]} == {"a", "b", "c"}

    def answer(question_type: str, value: str) -> dict:
        qid = by_type[question_type]["id"]
        return client.post(
            f"/api/student-quizzes/{quiz['id']}/questions/{qid}/answer", json={"answer": value}
        ).json()

    assert answer("true_false", "true")["correct"] is True
    assert answer("true_false", "false")["correct"] is False
    assert answer("output_prediction", "5")["correct"] is True
    assert answer("output_prediction", "32")["correct"] is False
    # One block id per line, indented as the puzzle needs (the Parsons composer's format).
    assert answer("parsons", "a\n    b\nc")["correct"] is True
    assert answer("parsons", "a\nb\nc")["correct"] is False
    passed = answer("coding", "def double(x):\n    return x + x")
    assert (passed["correct"], passed["passed_tests"], passed["total_tests"]) == (True, 2, 2)
    failed = answer("coding", "def double(x):\n    return x")
    assert failed["correct"] is False
    assert failed["passed_tests"] == 1


def test_another_course_cannot_reach_a_quiz(client: TestClient, course: dict) -> None:
    quiz = _create(client, course, [_question(course["subtopics"][0])])
    with get_session_factory()() as session:
        other = CourseRow(name="Other", owner_id=TEST_PROFESSOR_ID)
        session.add(other)
        session.commit()
        other_id = other.id
    response = client.get(f"/api/quizzes/{quiz['id']}", headers={"X-Course-Id": str(other_id)})
    assert response.status_code == 404


# -- The course assistant ----------------------------------------------------------------------


def test_the_agent_drafts_a_quiz_freely_and_publishes_only_on_approval(
    client: TestClient, course: dict
) -> None:
    assert toolset.tools["publish_quiz"].requires_approval
    assert not toolset.tools["create_quiz"].requires_approval

    overview = result_of(
        run(("list_quizzes", {}), course_id=course["id"]).all_messages(), "list_quizzes"
    )
    assert overview.approved_curriculum_version_id == course["version"]
    assert [s.subtopic_id for t in overview.syllabus for s in t.subtopics] == course["subtopics"]
    assert {t["id"] for t in overview.question_types} >= {"multiple_choice", "coding"}

    subs = course["subtopics"]
    saved = result_of(
        run(
            ("create_quiz", {"title": "Loops quiz", "questions": [_flat(_question(subs[0]))]}),
            course_id=course["id"],
        ).all_messages(),
        "create_quiz",
    )
    assert isinstance(saved, SavedQuiz), saved
    assert saved.status == "draft"
    assert saved.subtopics_without_questions == ["while loops", "Arguments"]

    true_false = _typed(
        subs[1],
        "true_false",
        prompt="A while loop can run zero times.",
        correct_answer=True,
        explanation="Its condition is checked first.",
    )
    added = result_of(
        run(
            ("add_quiz_questions", {"quiz_id": saved.quiz_id, "questions": [_flat(true_false)]}),
            course_id=course["id"],
        ).all_messages(),
        "add_quiz_questions",
    )
    assert added.question_count == 2

    call = ("publish_quiz", {"quiz_id": saved.quiz_id})
    assert isinstance(run(call, course_id=course["id"]).output, DeferredToolRequests)
    published = result_of(
        run(call, decision=True, course_id=course["id"]).all_messages(), "publish_quiz"
    )
    assert isinstance(published, PublishedQuiz), published
    assert published.status == "published"
    assert published.student_link == f"/students/quiz/{course['id']}"


def test_text_glued_to_a_closing_code_fence_is_moved_to_its_own_line() -> None:
    from app.quizzes.questions import prepare
    from app.quizzes.schemas import QuizQuestionIn

    question = prepare(
        QuizQuestionIn(
            subtopic_id=1,
            question_type="multiple_choice",
            content={
                "prompt": f"{FENCE}python\nx = 5\nprint(x)\n{FENCE}What is printed?",
                "options": ["5", "7"],
                "correct_option_index": 0,
                "explanation": "x is 5.",
            },
        ),
        topic_id=1,
        allowed_types=None,
        number=1,
    )
    assert question.prompt == f"{FENCE}python\nx = 5\nprint(x)\n{FENCE}\nWhat is printed?"


def test_a_parsons_puzzle_is_never_served_in_its_answer_order() -> None:
    """Seed 38 shuffles three blocks back into the stored order; the quiz rotates it."""
    blocks = [{"id": i, "text": f"line {i}", "indent": 0} for i in ("a", "b", "c")]
    row = QuizQuestionRow(
        id=38,
        subtopic_id=1,
        question_type="parsons",
        prompt="Order the lines.",
        content={"prompt": "Order the lines.", "blocks": blocks, "correct_order": ["a", "b", "c"]},
        explanation="",
    )
    served = [block["id"] for block in student_question(row).blocks or []]
    assert sorted(served) == ["a", "b", "c"]
    assert served != ["a", "b", "c"]

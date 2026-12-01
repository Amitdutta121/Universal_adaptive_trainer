"""Running a student's Python before submitting: output only, Python code questions only,
nothing graded or stored. Covers the quiz link and the adaptive classroom."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.test_blueprint_serving import RESPONSE_CASES, _bank_question, _course, _serve
from tests.test_quizzes import _create, _headers, _typed, course  # noqa: F401  (fixture)


def _published_quiz(client: TestClient, course: dict) -> tuple[int, dict[str, int]]:  # noqa: F811
    sub = course["subtopics"][2]
    quiz = _create(
        client,
        course,
        [
            _typed(
                sub,
                "coding",
                prompt="Write double(x) that returns twice x.",
                reference_solution="def double(x):\n    return 2 * x",
                tests=[{"assert": "assert double(2) == 4"}],
                explanation="Multiply by two.",
            ),
            _typed(
                sub,
                "true_false",
                prompt="Arguments bind by position by default.",
                correct_answer=True,
                explanation="Left to right.",
            ),
        ],
    )
    client.post(f"/api/quizzes/{quiz['id']}/publish", headers=_headers(course))
    ids = {q["question_type"]: q["id"] for q in quiz["questions"]}
    return quiz["id"], ids


def test_a_quiz_student_runs_python_and_sees_its_output(
    client: TestClient,
    course: dict,  # noqa: F811
) -> None:
    quiz_id, ids = _published_quiz(client, course)
    url = f"/api/student-quizzes/{quiz_id}/questions/{ids['coding']}/run"

    ran = client.post(url, json={"code": "name = input()\nprint('hi', name)", "stdin": "ada\n"})
    assert ran.status_code == 200, ran.text
    assert ran.json()["stdout"].strip() == "hi ada"
    assert ran.json()["exit_code"] == 0

    crashed = client.post(url, json={"code": "print(1 / 0)"}).json()
    assert crashed["exit_code"] != 0
    assert "ZeroDivisionError" in crashed["stderr"]

    # Running is not answering: the quiz's marking is untouched and a non-code question refuses.
    not_code = f"/api/student-quizzes/{quiz_id}/questions/{ids['true_false']}/run"
    assert client.post(not_code, json={"code": "print(1)"}).status_code == 422


def test_an_unpublished_quiz_cannot_run_code(
    client: TestClient,
    course: dict,  # noqa: F811
) -> None:
    quiz_id, ids = _published_quiz(client, course)
    client.post(f"/api/quizzes/{quiz_id}/unpublish", headers=_headers(course))
    url = f"/api/student-quizzes/{quiz_id}/questions/{ids['coding']}/run"
    assert client.post(url, json={"code": "print(1)"}).status_code == 404


def test_a_classroom_student_runs_their_own_open_attempt_only(
    client: TestClient, session: Session
) -> None:
    _, content, right, _ = next(case for case in RESPONSE_CASES if case[0] == "code_completion")
    owner = _course(client)
    set_id = _bank_question(session, owner["id"], "code_completion", content)
    served = _serve(client, set_id, "Ada")
    url = f"/api/attempts/{served['attempt_id']}/run"

    ran = client.post(url, json={"code": "print(6 * 7)"})
    assert ran.status_code == 200, ran.text
    assert ran.json()["stdout"].strip() == "42"

    # Another learner's token gets the same 404 as a missing attempt.
    token = client.headers.pop("X-Student-Token")
    assert client.post(url, json={"code": "print(1)"}).status_code == 404
    client.headers["X-Student-Token"] = token

    # Nothing was scored by running; once answered, the attempt no longer runs.
    assert client.get(f"/api/attempts/{served['attempt_id']}").json()["score"] is None
    client.post(f"/api/attempts/{served['attempt_id']}/answer", json={"answer": right})
    assert client.post(url, json={"code": "print(1)"}).status_code == 422

"""bp5 (ADR-086): blueprint questions served to students and graded, adaptive and static quiz.

Three things are proved here:

1. **The whitelist.** For every registered blueprint, the adaptive payload
   (``ServedQuestionOut``) and the quiz payload (``StudentQuizQuestionOut``) carry no answer key
   field anywhere in their JSON, and no explanation or reference solution text.
2. **Adaptive end to end.** A course created through the API with ``allowed_blueprints`` serves
   one question of each of the eight responses (and a programmatic table and diagram question,
   one seeded copy per attempt) and grades a right and a wrong answer through
   ``plan_for_blueprint``.
3. **Static quiz end to end.** The same course builds, publishes, serves and marks a quiz of
   blueprint questions, written as the course assistant writes them; programmatic blueprints and
   blueprints the course does not enable are refused.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.assessment.blueprints import (
    BLUEPRINTS,
    QuestionBlueprint,
    carries_stimulus,
    compat_question_type,
    get_blueprint,
)
from app.assessment.serving import response_type_of
from app.domain.enums import CurriculumStatus, Difficulty, QuestionStatus
from app.persistence.models import (
    CurriculumVersionRow,
    QuestionRow,
    QuestionSubtopicRow,
    QuestionVariantRow,
    QuizQuestionRow,
    SubtopicRow,
    TopicRow,
)
from app.persistence.repositories import QuestionSetRepository
from app.quizzes.questions import student_question
from app.web.routes.api.schemas import ServedQuestionOut
from app.web.routes.api.students import STUDENT_HEADER
from tests.agent_support import result_of, run

#: Answer-key fields that must never appear, as a key, anywhere in a student payload.
ANSWER_KEYS = frozenset(
    {
        "correct_option_index",
        "correct_option_indices",
        "correct_answer",
        "expected",
        "expected_output",
        "value",
        "calculation",
        "correct_order",
        "reference_solution",
        "tests",
        "program",
        "explanation",
        "figure_program",
        "relative_tolerance",
        "absolute_tolerance",
        "normalizer",
    }
)
EXPLANATION = "Secret-explanation-text: worked out step by step."
REFERENCE = "def double(n):\n    return n * 2  # secret-reference\n"
SVG_KEY = "1/" + "a" * 64 + ".svg"

STIMULI: dict[str, dict[str, Any]] = {
    "code": {"kind": "code", "language": "python", "source": "print(41 + 1)\n"},
    "diagram": {
        "kind": "diagram",
        "source": 'flowchart LR\n  A["A"] --> B["B"]\n  B --> C["C"]',
        "alt": "A points to B, B points to C.",
        "caption": "A path",
    },
    "chart": {
        "kind": "chart",
        "chart": {
            "type": "bar",
            "data": {"labels": ["a", "b"], "datasets": [{"label": "n", "data": [2, 4]}]},
        },
        "alt": "a is 2, b is 4.",
    },
    "table": {
        "kind": "table",
        "columns": ["Pass", "Comparisons"],
        "rows": [["1", "4"], ["2", "2"]],
        "alt": "Pass 1 made 4 comparisons, pass 2 made 2.",
    },
    "svg": {"kind": "svg", "file": SVG_KEY, "alt": "A rising curve."},
}


def _answer_fields(bp: QuestionBlueprint) -> dict[str, Any]:
    """Every answer field the response stores, optional ones included, so a leak shows."""
    if bp.response == "multiple_choice":
        return {"options": ["40", "42", "43"], "correct_option_index": 1}
    if bp.response == "multiple_select":
        return {"options": ["a", "b", "c", "d"], "correct_option_indices": [0, 2]}
    if bp.response == "true_false":
        return {"correct_answer": True}
    if bp.response == "short_text":
        return {"expected": "42", "normalizer": "exact"}
    if bp.response == "numeric":
        return {
            "value": 6,
            "unit": "",
            "calculation": "2*3",
            "relative_tolerance": 0.01,
            "absolute_tolerance": 0.0,
        }
    if bp.response == "equation":
        return {"expected": "n*(n-1)/2", "variables": ["n"]}
    if bp.response == "ordering":
        return {
            "blocks": [
                {"id": "head", "text": "for x in xs:", "indent": 0},
                {"id": "body", "text": "print(x)", "indent": 1},
            ],
            "correct_order": ["head", "body"],
        }
    return {
        "reference_solution": REFERENCE,
        "tests": [{"assert": "assert double(2) == 4"}],
    }


def _content(bp: QuestionBlueprint) -> dict[str, Any]:
    content: dict[str, Any] = {"prompt": "What is it?", "explanation": EXPLANATION}
    if bp.stimulus != "none":
        content["stimulus"] = STIMULI[bp.stimulus]
    if bp.id == "code_completion":
        content["stimulus"] = {"kind": "code", "source": "def double(n):\n    ___\n"}
    return {**content, **_answer_fields(bp)}


def _keys(value: Any) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for item in value.values() for k in _keys(item)}
    if isinstance(value, list):
        return {k for item in value for k in _keys(item)}
    return set()


def _assert_no_answer(payload: dict[str, Any]) -> None:
    leaked = _keys(payload) & ANSWER_KEYS
    assert not leaked, f"answer fields in a student payload: {sorted(leaked)}"
    text = json.dumps(payload)
    assert "Secret-explanation-text" not in text
    assert "secret-reference" not in text


def _served(bp: QuestionBlueprint, content: dict[str, Any]) -> dict[str, Any]:
    attempt = SimpleNamespace(
        id=11,
        session_id=1,
        ordinal=1,
        requested_difficulty=Difficulty.EASY,
        served_difficulty=Difficulty.EASY,
        subtopic_id=None,
    )
    question = SimpleNamespace(
        id=5,
        question_type=compat_question_type(bp),
        blueprint_id=bp.id,
        prompt=content["prompt"],
        content=content,
    )
    served = SimpleNamespace(attempt=attempt, question=question, resumed=False, fallback_used=False)
    return ServedQuestionOut.from_served(served).model_dump(mode="json")


@pytest.mark.parametrize("bp", BLUEPRINTS, ids=lambda bp: bp.id)
def test_no_blueprint_leaks_its_answer_to_a_student(bp: QuestionBlueprint) -> None:
    content = _content(bp)
    quiz_row = QuizQuestionRow(
        id=9,
        subtopic_id=1,
        position=0,
        question_type=compat_question_type(bp).value,
        blueprint_id=bp.id,
        prompt=content["prompt"],
        content=content,
        explanation=EXPLANATION,
    )
    for payload in (_served(bp, content), student_question(quiz_row).model_dump(mode="json")):
        _assert_no_answer(payload)
        assert payload["blueprint_id"] == bp.id
        assert payload["response_type"] == bp.response
        if bp.stimulus == "none":
            assert payload["stimulus"] is None
        else:
            assert payload["stimulus"]["kind"] == bp.stimulus
        assert payload["multi_select"] is (bp.response == "multiple_select")
        if bp.response == "ordering":
            assert payload["allow_indent"] is bool(bp.options.get("allow_indent"))
            assert {block["indent"] for block in payload["blocks"]} == {0}
        if bp.response == "code_editor":
            assert payload["code_language"] == "python"


def test_response_type_of_reads_the_blueprint_then_the_legacy_type() -> None:
    assert response_type_of("text_multi_select", None) == "multiple_select"
    assert response_type_of("text_multi_select", "multiple_choice") == "multiple_select"
    assert response_type_of(None, "parsons") == "ordering"
    assert response_type_of("no_such_blueprint", "coding") is None
    assert response_type_of(None, "not_a_type") is None
    assert response_type_of(None, None) is None


def test_a_programmatic_copy_shows_its_own_stimulus_and_never_the_program() -> None:
    bp = get_blueprint("prog_table_numeric")
    content = {**_content(bp), "program": "def generate(seed): ..."}
    payload = _served(bp, content)
    _assert_no_answer(payload)
    assert payload["stimulus"]["rows"] == STIMULI["table"]["rows"]


def test_an_unshowable_stimulus_is_dropped_not_published_raw() -> None:
    bp = get_blueprint("table_mcq")
    content = {**_content(bp), "stimulus": {"kind": "table", "columns": [], "secret": 1}}
    assert _served(bp, content)["stimulus"] is None


# -- end to end: a new blueprint course ------------------------------------------------------


def _course(client: TestClient, blueprints: list[str] | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"name": "Algorithms"}
    if blueprints is not None:
        body["allowed_blueprints"] = blueprints
    response = client.post("/api/courses", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def _syllabus(session: Session, course_id: int) -> tuple[int, int, int]:
    """An approved syllabus of the course: (version id, topic id, subtopic id)."""
    version = CurriculumVersionRow(
        course_id=course_id,
        label="Syllabus v1",
        status=CurriculumStatus.APPROVED,
        approved_at=datetime.now(UTC),
    )
    session.add(version)
    session.flush()
    topic = TopicRow(curriculum_version_id=version.id, name="Graphs", position=0)
    session.add(topic)
    session.flush()
    subtopic = SubtopicRow(topic_id=topic.id, name="Traversal", position=0)
    session.add(subtopic)
    session.commit()
    return version.id, topic.id, subtopic.id


def _bank_question(
    session: Session,
    course_id: int,
    blueprint_id: str,
    content: dict[str, Any],
    variants: list[dict[str, Any]] | None = None,
) -> int:
    """One approved blueprint question (as an approved round stores it), frozen in a set."""
    bp = get_blueprint(blueprint_id)
    version_id, topic_id, subtopic_id = _syllabus(session, course_id)
    tests = content.get("tests")
    question = QuestionRow(
        prompt=content["prompt"],
        curriculum_version_id=version_id,
        topic_id=topic_id,
        question_type=compat_question_type(bp),
        blueprint_id=bp.id,
        difficulty=Difficulty.EASY,
        status=QuestionStatus.APPROVED,
        content=content,
        tests=json.dumps(tests) if tests is not None else None,
        generator_name="test",
        generator_version="1",
    )
    session.add(question)
    session.flush()
    session.add(QuestionSubtopicRow(question_id=question.id, subtopic_id=subtopic_id))
    for ordinal, copy in enumerate(variants or []):
        session.add(
            QuestionVariantRow(
                question_id=question.id,
                course_id=course_id,
                seed=ordinal + 1,
                ordinal=ordinal,
                content=copy,
                prompt=copy["prompt"],
                reference_solution=None,
            )
        )
    frozen = QuestionSetRepository(session).create(
        label="Week 1", question_ids=[question.id], curriculum_version_id=version_id
    )
    session.commit()
    return frozen.id


def _serve(client: TestClient, set_id: int, name: str) -> dict[str, Any]:
    enrolled = client.post(
        "/api/students", json={"display_name": name, "email": f"{name.lower()}@example.edu"}
    )
    assert enrolled.status_code == 201, enrolled.text
    client.headers[STUDENT_HEADER] = enrolled.json()["resume_token"]
    started = client.post(
        "/api/training-sessions",
        json={"student_id": enrolled.json()["id"], "set_version_id": set_id},
    )
    assert started.status_code == 201, started.text
    served = client.get(f"/api/training-sessions/{started.json()['id']}/next")
    assert served.status_code == 200, served.text
    return served.json()


def _answer(client: TestClient, attempt_id: int, answer: str) -> float:
    response = client.post(f"/api/attempts/{attempt_id}/answer", json={"answer": answer})
    assert response.status_code == 200, response.text
    return response.json()["score"]


def _q(prompt: str, **fields: Any) -> dict[str, Any]:
    return {"prompt": prompt, "explanation": EXPLANATION, **fields}


#: One direct blueprint per response: (blueprint, content, right answer, wrong answer).
RESPONSE_CASES: list[tuple[str, dict[str, Any], str, str]] = [
    (
        "text_mcq",
        _q("Which structure is FIFO?", options=["stack", "queue", "heap"], correct_option_index=1),
        "1",
        "0",
    ),
    (
        "text_multi_select",
        _q(
            "Which are stable sorts?",
            options=["merge sort", "heap sort", "insertion sort", "quick sort"],
            correct_option_indices=[0, 2],
        ),
        "0,2",
        "0",
    ),
    ("text_tf", _q("BFS uses a queue.", correct_answer=True), "true", "false"),
    (
        "code_trace_text",
        _q(
            "What does the program print?",
            stimulus=STIMULI["code"],
            expected="42",
            normalizer="exact",
        ),
        "42",
        "41",
    ),
    (
        "text_numeric",
        _q("A loop runs 2 times 3 times. How many iterations?", value=6, unit="",
           calculation="2*3"),
        "6",
        "7",
    ),
    (
        "text_equation",
        _q("How many edges does a complete graph on n nodes have?", expected="n*(n-1)/2",
           variables=["n"]),
        "(n^2 - n)/2",
        "n^2",
    ),
    (
        "text_ordering",
        _q(
            "Order the handshake.",
            blocks=[
                {"id": "a", "text": "SYN"},
                {"id": "b", "text": "SYN-ACK"},
                {"id": "c", "text": "ACK"},
            ],
            correct_order=["a", "b", "c"],
        ),
        "a,b,c",
        "b,a,c",
    ),
    (
        "code_parsons",
        _q("Arrange the loop.", **_answer_fields(get_blueprint("code_parsons"))),
        "head\n    body",
        "head\nbody",
    ),
    (
        "code_completion",
        _q(
            "Finish double(n).",
            stimulus={"kind": "code", "source": "def double(n):\n    ___\n"},
            reference_solution=REFERENCE,
            tests=[{"assert": "assert double(2) == 4"}, {"assert": "assert double(0) == 0"}],
        ),
        "def double(n):\n    return n * 2\n",
        "def double(n):\n    return n\n",
    ),
]  # fmt: skip


def test_the_cases_cover_all_eight_responses() -> None:
    covered = {get_blueprint(case[0]).response for case in RESPONSE_CASES}
    assert covered == {
        "multiple_choice",
        "multiple_select",
        "true_false",
        "short_text",
        "numeric",
        "equation",
        "ordering",
        "code_editor",
    }


def test_a_new_course_enables_the_blueprints_it_names(client: TestClient) -> None:
    course = _course(client, ["text_mcq", "table_mcq"])
    assert course["allowed_blueprints"] == ["text_mcq", "table_mcq"]
    every = _course(client)
    assert every["allowed_blueprints"] == [bp.id for bp in BLUEPRINTS]

    # A course none of whose question types runs code gets no Python ``code`` blueprints by
    # default, so its generator and judges are never told about Python.
    physics = client.post("/api/courses", json={"name": "Mechanics", "subject": "physics"})
    assert physics.status_code == 201, physics.text
    assert physics.json()["allowed_blueprints"] == [
        bp.id for bp in BLUEPRINTS if bp.group != "code"
    ]

    for refused in (["no_such_blueprint"], []):
        response = client.post("/api/courses", json={"name": "X", "allowed_blueprints": refused})
        assert response.status_code == 422, response.text


def test_the_catalog_groups_every_blueprint(client: TestClient) -> None:
    groups = client.get("/api/courses/catalog").json()["blueprint_groups"]
    assert [group["id"] for group in groups] == ["quick", "code", "maths", "visual", "programmatic"]
    listed = [bp for group in groups for bp in group["blueprints"]]
    assert sorted(bp["id"] for bp in listed) == sorted(bp.id for bp in BLUEPRINTS)
    trace = next(bp for bp in listed if bp["id"] == "code_trace_mcq")
    assert trace["stimulus"] == "code"
    assert trace["response"] == "multiple_choice"
    assert trace["mode"] == "direct"
    assert trace["verified_by"]
    assert trace["offerable"] is True


@pytest.mark.parametrize(
    ("blueprint_id", "content", "right", "wrong"),
    RESPONSE_CASES,
    ids=[c[0] for c in RESPONSE_CASES],
)
def test_the_classroom_serves_and_grades_every_response(
    client: TestClient,
    session: Session,
    blueprint_id: str,
    content: dict[str, Any],
    right: str,
    wrong: str,
) -> None:
    bp = get_blueprint(blueprint_id)
    course = _course(client)
    set_id = _bank_question(session, course["id"], blueprint_id, content)

    first = _serve(client, set_id, "Ada")
    _assert_no_answer(first)
    assert first["blueprint_id"] == blueprint_id
    assert first["response_type"] == bp.response
    assert (first["stimulus"] is not None) == carries_stimulus(bp)
    assert _answer(client, first["attempt_id"], right) == 100.0

    second = _serve(client, set_id, "Grace")
    assert _answer(client, second["attempt_id"], wrong) < 100.0

    listed = client.get("/api/questions", params={"blueprint_id": blueprint_id}, headers={}).json()
    assert [q["blueprint_id"] for q in listed["questions"]] == [blueprint_id]
    # The review page, a past attempt and the quiz editor pick the widget from this, not by
    # guessing from the key (a select-all key must never fall back to single choice).
    assert [q["response_type"] for q in listed["questions"]] == [bp.response]


def _table_copy(rows: list[list[str]], key: int) -> dict[str, Any]:
    return _q(
        "Which pass made the most comparisons?",
        stimulus={**STIMULI["table"], "rows": rows},
        options=["Pass 1", "Pass 2", "Pass 3"],
        correct_option_index=key,
    )


def _diagram_copy(edges: str, value: int) -> dict[str, Any]:
    return _q(
        "How many edges does the graph have?",
        stimulus={"kind": "diagram", "source": f"flowchart LR\n{edges}", "alt": "A graph."},
        value=value,
        unit="",
        calculation=str(value),
    )


PROGRAMMATIC_CASES: list[tuple[str, list[dict[str, Any]], list[str]]] = [
    (
        "prog_table_mcq",
        [
            _table_copy([["1", "9"], ["2", "3"], ["3", "1"]], 0),
            _table_copy([["1", "1"], ["2", "3"], ["3", "9"]], 2),
        ],
        ["0", "2"],
    ),
    (
        "prog_diagram_numeric",
        [
            _diagram_copy('  A["A"] --> B["B"]\n  B --> C["C"]\n  C --> D["D"]', 3),
            _diagram_copy('  A["A"] --> B["B"]\n  A --> C["C"]\n  B --> C\n  C --> D["D"]\n'
                          '  D --> E["E"]', 5),
        ],
        ["3", "5"],
    ),
]  # fmt: skip


@pytest.mark.parametrize(
    ("blueprint_id", "copies", "keys"), PROGRAMMATIC_CASES, ids=[c[0] for c in PROGRAMMATIC_CASES]
)
def test_each_attempt_gets_one_seeded_copy_and_is_graded_against_it(
    client: TestClient,
    session: Session,
    blueprint_id: str,
    copies: list[dict[str, Any]],
    keys: list[str],
) -> None:
    course = _course(client)
    # The question row holds copy 0, as programmatic generation stores it.
    set_id = _bank_question(session, course["id"], blueprint_id, copies[0], variants=copies)

    seen: set[int] = set()
    for name in ("Ada", "Grace", "Alan"):
        served = _serve(client, set_id, name)
        _assert_no_answer(served)
        assert served["stimulus"]["kind"] == get_blueprint(blueprint_id).stimulus
        # The copy is fixed by the attempt id, and the payload shows that copy's stimulus.
        index = served["attempt_id"] % len(copies)
        seen.add(index)
        stimulus = served["stimulus"]
        expected = copies[index]["stimulus"]
        assert stimulus.get("rows", stimulus.get("source")) == expected.get(
            "rows", expected.get("source")
        )
        other = keys[1 - index]
        if name == "Grace":
            # The other copy's key is wrong for this copy.
            assert _answer(client, served["attempt_id"], other) == 0.0
        else:
            assert _answer(client, served["attempt_id"], keys[index]) == 100.0
    assert seen == {0, 1}


# -- end to end: a static quiz of blueprint questions ----------------------------------------


def _quiz_question(subtopic_id: int, blueprint_id: str, content: dict[str, Any]) -> dict:
    return {"subtopic_id": subtopic_id, "blueprint_id": blueprint_id, "content": content}


def _quiz_course(client: TestClient, session: Session) -> dict[str, Any]:
    course = _course(client)
    version_id, topic_id, subtopic_id = _syllabus(session, course["id"])
    return {
        "id": course["id"],
        "version": version_id,
        "topic": topic_id,
        "subtopic": subtopic_id,
        "headers": {"X-Course-Id": str(course["id"])},
    }


def test_a_blueprint_quiz_is_built_served_and_marked_for_every_response(
    client: TestClient, session: Session
) -> None:
    course = _quiz_course(client, session)
    questions = [
        _quiz_question(course["subtopic"], blueprint_id, content)
        for blueprint_id, content, _, _ in RESPONSE_CASES
    ]
    created = client.post(
        "/api/quizzes",
        json={
            "curriculum_version_id": course["version"],
            "title": "Week 1",
            "questions": questions,
        },
        headers=course["headers"],
    )
    assert created.status_code == 201, created.text
    quiz = created.json()
    assert [q["blueprint_id"] for q in quiz["questions"]] == [c[0] for c in RESPONSE_CASES]
    published = client.post(f"/api/quizzes/{quiz['id']}/publish", headers=course["headers"])
    assert published.status_code == 200, published.text

    topic = client.get(f"/api/student-quizzes/{quiz['id']}/topics/{course['topic']}")
    assert topic.status_code == 200, topic.text
    served = topic.json()["questions"]
    assert len(served) == len(RESPONSE_CASES)
    for payload, (blueprint_id, _content, right, wrong) in zip(served, RESPONSE_CASES, strict=True):
        bp = get_blueprint(blueprint_id)
        _assert_no_answer(payload)
        assert payload["blueprint_id"] == blueprint_id
        assert payload["response_type"] == bp.response
        assert (payload["stimulus"] is not None) == carries_stimulus(bp)
        url = f"/api/student-quizzes/{quiz['id']}/questions/{payload['id']}/answer"
        marked = client.post(url, json={"answer": right})
        assert marked.status_code == 200, marked.text
        assert marked.json()["correct"] is True, (blueprint_id, marked.json())
        assert marked.json()["explanation"] == EXPLANATION
        assert client.post(url, json={"answer": wrong}).json()["correct"] is False


def test_a_quiz_question_must_be_a_valid_enabled_direct_blueprint(
    client: TestClient, session: Session
) -> None:
    course_id = _course(client, ["text_mcq", "prog_table_mcq"])["id"]
    version_id, _, subtopic_id = _syllabus(session, course_id)
    headers = {"X-Course-Id": str(course_id)}

    def create(question: dict) -> Any:
        return client.post(
            "/api/quizzes",
            json={"curriculum_version_id": version_id, "title": "Q", "questions": [question]},
            headers=headers,
        )

    mcq = RESPONSE_CASES[0][1]
    not_enabled = create(_quiz_question(subtopic_id, "text_tf", _q("x", correct_answer=True)))
    assert not_enabled.status_code == 422
    assert "does not enable" in not_enabled.json()["error"]["message"]
    computed = create(_quiz_question(subtopic_id, "prog_table_mcq", _table_copy([["1"]], 0)))
    assert computed.status_code == 422
    assert "computed-variant" in computed.json()["error"]["message"]
    bad_key = create(_quiz_question(subtopic_id, "text_mcq", {**mcq, "correct_option_index": 7}))
    assert bad_key.status_code == 422
    neither = create({"subtopic_id": subtopic_id, "content": mcq})
    assert neither.status_code == 422
    assert create(_quiz_question(subtopic_id, "text_mcq", mcq)).status_code == 201


def test_a_failing_cross_check_refuses_a_quiz_question(
    client: TestClient, session: Session
) -> None:
    course = _quiz_course(client, session)
    wrong_output = _q(
        "What does the program print?", stimulus=STIMULI["code"], expected="41", normalizer="exact"
    )
    response = client.post(
        "/api/quizzes",
        json={
            "curriculum_version_id": course["version"],
            "title": "Q",
            "questions": [_quiz_question(course["subtopic"], "code_trace_text", wrong_output)],
        },
        headers=course["headers"],
    )
    assert response.status_code == 422, response.text
    assert "code_trace_output_verified" in response.json()["error"]["detail"]


def test_the_assistant_writes_a_quiz_on_the_courses_blueprints(
    client: TestClient, session: Session
) -> None:
    course = _quiz_course(client, session)
    overview = result_of(
        run(("list_quizzes", {}), course_id=course["id"]).all_messages(), "list_quizzes"
    )
    listed = {item["id"] for item in overview.blueprints}
    assert "diagram_mcq" in listed
    assert not any(item.startswith("prog_") for item in listed)

    question = {
        "blueprint_id": "diagram_mcq",
        "subtopic_id": course["subtopic"],
        "prompt": "Which node is reached last?",
        "stimulus": STIMULI["diagram"],
        "options": ["A", "B", "C"],
        "correct_option_index": 2,
        "explanation": EXPLANATION,
    }
    saved = result_of(
        run(
            ("create_quiz", {"title": "Graphs", "questions": [question]}),
            course_id=course["id"],
        ).all_messages(),
        "create_quiz",
    )
    assert saved.question_count == 1, saved
    detail = client.get(f"/api/quizzes/{saved.quiz_id}", headers=course["headers"]).json()
    stored = detail["questions"][0]
    assert stored["blueprint_id"] == "diagram_mcq"
    assert stored["content"]["stimulus"]["kind"] == "diagram"

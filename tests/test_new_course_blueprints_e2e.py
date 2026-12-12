"""bp7: a brand-new CS course goes the whole way on blueprints (ADR-086). LLM faked.

One course is created through the API and taken through every step a professor and a student
take, with only the model faked (the code and the programs really run on the local executor):

1. **Design.** ``design_curriculum`` -> ``suggest_styles`` -> ``approve_design``, the designer
   choosing eight blueprints across code, visual, quick and programmatic groups. Each new style
   is drafted on its blueprint by the real drafter and checks.
2. **Round 1.** The round the approval queued runs with a fake model. Every stored question
   passes the four deterministic stages (re-run here independently on every stored copy),
   carries its ``blueprint_id``, and a programmatic one carries K ``question_variants``.
3. **Review.** Every question is approved through the review queue, the professor's view
   showing each programmatic question's K copies; the classroom link freezes them.
4. **Adaptive.** One student answers everything right and walks the whole curriculum (BKT
   mastery rises on every answer); another answers each topic wrong in a focused run (exact
   scores, mastery falls), a programmatic copy graded against its own key only.
5. **Static quiz.** The direct questions (programmatic ones are refused by design) plus the
   responses the bank lacks, so all eight responses are marked with exact scores.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import select

from app.adaptive.scoring import chance_of_guessing
from app.adaptive.state import hold_short_of_ceiling, update_mastery
from app.assessment.blueprints import compose_draft_model, get_blueprint
from app.course_design import approve, design_catalogue, design_curriculum, suggest_styles
from app.course_design.design import suggest_recipes
from app.curriculum.drafting import DraftBrief
from app.domain.enums import Difficulty, QuestionStatus, RoundStatus
from app.domain.mastery import TOPIC_ADVANCE_CEILING, bkt_parameters_for
from app.domain.questions import Question
from app.evaluation import DifficultyVerdict, GeneratabilityVerdict
from app.evaluation.schema import IssuesVerdict, SubtopicVerdict
from app.generation import rounds
from app.generation.facets import FacetList
from app.generation.programmatic import ProgramDraft
from app.persistence.database import get_session_factory
from app.persistence.models import (
    BookRow,
    ChunkRow,
    GenerationRoundRow,
    QuestionRow,
    QuestionVariantRow,
    TopicRow,
)
from app.persistence.repositories import BookRepository, ChunkRepository
from app.validation.blueprint_checks import content_checks
from app.validation.shared import check_shared
from app.web.routes.api.students import STUDENT_HEADER
from tests.llm_fakes import as_live, verdict_for
from tests.test_blueprint_serving import RESPONSE_CASES, _assert_no_answer
from tests.test_blueprint_styles import (
    BFS_GRAPH,
    EXAMPLES,
    RECIPES,
    Planner,
    RecordingQueue,
    StyleDrafter,
)
from tests.test_experimental_recipes import DRAFT as RECIPE_DRAFT
from tests.test_programmatic_blueprints import PROG_DIAGRAM_MCQ, PROG_TABLE_NUMERIC
from tests.test_tutorial_generator import QueuedClient

# -- the course ---------------------------------------------------------------------------------

BRIEF = DraftBrief(
    title="Computing Foundations",
    description="Data structures, algorithms, networks and caches for second-year students.",
)

#: (topic, subtopic, the one blueprint the designer gives it). One subtopic per topic, so the
#: adaptive walk and a focused run each land on one blueprint.
PLAN: list[tuple[str, str, str]] = [
    ("Stacks", "Stack operations", "code_trace_mcq"),
    ("Debugging", "Loop bounds", "code_debugging"),
    ("Sorting analysis", "Counting comparisons", "table_numeric"),
    ("Graph traversal", "Breadth-first search", "diagram_mcq"),
    ("Transport protocols", "TCP and UDP", "text_multi_select"),
    ("Connections", "TCP handshake", "text_ordering"),
    ("Shortest paths", "Dijkstra's algorithm", "prog_diagram_mcq"),
    ("Caches", "LRU replacement", "prog_table_numeric"),
]
BLUEPRINT_IDS = [bp for _, _, bp in PLAN]
PROGRAMMATIC = {"prog_diagram_mcq", "prog_table_numeric"}
CURRICULUM = {
    "analysis": "-",
    "label": "Computing Foundations",
    "out_of_scope": [],
    "topics": [{"name": topic, "subtopics": [{"name": sub}]} for topic, sub, _ in PLAN],
}

# -- style worked examples for the blueprints test_blueprint_styles does not cover ---------------

SUM_BUGGY = (
    "def total(xs):\n    result = 0\n    for i in range(len(xs) - 1):\n"
    "        result += xs[i]\n    return result\n"
)
SUM_FIXED = SUM_BUGGY.replace("range(len(xs) - 1)", "range(len(xs))")


def _debugging_example(name: str, last: int) -> dict[str, Any]:
    """A buggy sum that skips the last item: it passes the empty-list test and fails the others
    (1 of 3), so a student submitting it unchanged scores exactly a third."""
    return {
        "prompt": f"{name}(xs) should return the sum of the list, but it returns the wrong value. "
        "Fix it.",
        "stimulus": {"kind": "code", "source": SUM_BUGGY.replace("total", name)},
        "answer_fields": {
            "reference_solution": SUM_FIXED.replace("total", name),
            "tests": [
                {"assert": f"assert {name}([1, 2, {last}]) == {3 + last}"},
                {"assert": f"assert {name}([]) == 0"},
                {"assert": f"assert {name}([5]) == 5"},
            ],
        },
        "explanation": "The loop stops one item early; range(len(xs)) visits every item.",
    }


STYLE_EXAMPLES: dict[str, list[dict[str, Any]]] = {
    **EXAMPLES,
    "code_debugging": [_debugging_example("total", 3), _debugging_example("add_all", 4)],
    # A programmatic style's worked examples are its copies' shape, written out.
    "prog_diagram_mcq": EXAMPLES["diagram_mcq"],
    "prog_table_numeric": EXAMPLES["table_numeric"],
}


def _style(blueprint_id: str) -> dict[str, Any]:
    """What the fake drafter writes: medium only, so round 1 has one cell per subtopic and the
    difficulty judge agrees with every target."""
    return {
        "slug": blueprint_id,
        "name": blueprint_id.replace("_", " ").capitalize(),
        "summary": "One way of asking.",
        "blueprint_id": blueprint_id,
        "difficulty_range": ["medium"],
        "checked_by": "Deterministic checks",
        "examples": STYLE_EXAMPLES[blueprint_id],
    }


# -- what the fake generator writes, varied per call so a cell's second target is no duplicate ---

Ids = tuple[int, list[int]]
DraftMaker = Callable[[Ids, int], BaseModel]


def _direct(blueprint_id: str, ids: Ids, **fields: Any) -> BaseModel:
    model = compose_draft_model(get_blueprint(blueprint_id))
    return model(topic_id=ids[0], subtopic_ids=ids[1], **fields)


def _trace_mcq(ids: Ids, n: int) -> BaseModel:
    # Always prints 4; the distractors are the other values the stack held.
    return _direct(
        "code_trace_mcq",
        ids,
        prompt="What does the program print?",
        stimulus={
            "kind": "code",
            "source": f"stack = []\nfor x in [3, 1, 4, {n + 5}]:\n    stack.append(x)\n"
            "stack.pop()\nprint(stack[-1])\n",
        },
        options=["4", "1", str(n + 5)],
        correct_option_index=0,
        explanation=f"{n + 5} is popped, leaving 4 on top.",
    )


def _debugging(ids: Ids, n: int) -> BaseModel:
    example = _debugging_example(["total", "add_all", "list_sum", "sum_items"][n % 4], 3 + n)
    return _direct(
        "code_debugging",
        ids,
        prompt=example["prompt"],
        stimulus=example["stimulus"],
        explanation=example["explanation"],
        **example["answer_fields"],
    )


def _table_numeric(ids: Ids, n: int) -> BaseModel:
    first = 4 + n
    return _direct(
        "table_numeric",
        ids,
        prompt="The table lists how many comparisons each pass of a sort made. How many "
        "comparisons were made in total?",
        stimulus={
            "kind": "table",
            "columns": ["Pass", "Comparisons"],
            "rows": [["1", str(first)], ["2", "3"], ["3", "2"], ["4", "1"]],
            "alt": f"Passes 1 to 4 made {first}, 3, 2 and 1 comparisons.",
        },
        value=first + 6,
        unit="",
        calculation=f"{first} + 3 + 2 + 1",
        explanation="Add the comparisons of every pass.",
    )


#: BFS from A in label order visits A, B, C, D, E.
BFS_ASKS = [("third", "C"), ("last", "E"), ("fourth", "D"), ("second", "B")]


def _diagram_mcq(ids: Ids, n: int) -> BaseModel:
    which, key = BFS_ASKS[n % len(BFS_ASKS)]
    options = [key, *(node for node in "BCDE" if node != key)]
    return _direct(
        "diagram_mcq",
        ids,
        prompt="Breadth-first search starts at A and visits neighbours in label order. "
        f"Which node is visited {which}?",
        stimulus=BFS_GRAPH,
        options=options,
        correct_option_index=0,
        explanation=f"BFS visits A, B, C, D, E, so {key} is {which}.",
    )


MULTI_SELECT = [
    ("Which of these protocols run over TCP?", ["HTTP/1.1", "DNS over UDP", "SMTP", "RTP"]),
    ("Which of these fields are in an IPv4 header?", ["TTL", "Source port", "Protocol", "ACK"]),
    ("Which of these transport protocols are connection-oriented?", ["TCP", "UDP", "SCTP", "IP"]),
]


def _multi_select(ids: Ids, n: int) -> BaseModel:
    prompt, options = MULTI_SELECT[n % len(MULTI_SELECT)]
    return _direct(
        "text_multi_select",
        ids,
        prompt=prompt,
        options=options,
        correct_option_indices=[0, 2],
        explanation="The first and third options are correct; the others are not.",
    )


ORDERINGS = [
    (
        "opening a TCP connection",
        ["Client sends SYN", "Server replies SYN-ACK", "Client sends ACK"],
    ),
    ("resolving a host name", ["Check the local cache", "Ask the resolver", "Use the address"]),
    ("closing a TCP connection", ["Client sends FIN", "Server acknowledges", "Server sends FIN"]),
]


def _ordering(ids: Ids, n: int) -> BaseModel:
    what, steps = ORDERINGS[n % len(ORDERINGS)]
    blocks = [{"id": chr(ord("a") + i), "text": text} for i, text in enumerate(steps)]
    return _direct(
        "text_ordering",
        ids,
        prompt=f"Put the steps of {what} in order.",
        blocks=blocks,
        correct_order=[block["id"] for block in blocks],
        explanation="The steps happen in this order.",
    )


def _program(source: str) -> DraftMaker:
    def make(ids: Ids, n: int) -> BaseModel:
        # A fresh seed offset per call, so a cell's second question draws other data.
        program = source.replace("random.Random(seed)", f"random.Random(seed + {100 * n})")
        return ProgramDraft(topic_id=ids[0], subtopic_ids=ids[1], program=program)

    return make


DRAFTS: dict[str, DraftMaker] = {
    "code_trace_mcq": _trace_mcq,
    "code_debugging": _debugging,
    "table_numeric": _table_numeric,
    "diagram_mcq": _diagram_mcq,
    "text_multi_select": _multi_select,
    "text_ordering": _ordering,
    "prog_diagram_mcq": _program(PROG_DIAGRAM_MCQ),
    "prog_table_numeric": _program(PROG_TABLE_NUMERIC),
}


class RoundModel:
    """The round's one model: facets, generatability, the generator and the four judges.

    The generator answers each blueprint's draft (a programmatic one is named in the prompt,
    since every program shares :class:`ProgramDraft`); the judges agree with the question just
    drafted, so nothing but the deterministic stages decides what is stored. Any other call
    fails the test, so no unexpected model step can hide behind a default.
    """

    description = "fake/round-model"

    def __init__(self, ids: dict[str, Ids]) -> None:
        self.ids = ids
        self.by_model = {compose_draft_model(get_blueprint(bp)): bp for bp in ids}
        self.drafted: Counter[str] = Counter()
        self.current: Ids = next(iter(ids.values()))

    def _blueprint(self, prompt: str, response_model: type[BaseModel]) -> str:
        if response_model is ProgramDraft:
            named = re.findall(r'" \((prog_\w+)\)', prompt)
            assert len(set(named)) == 1, named
            return named[0]
        return self.by_model[response_model]

    def complete_structured(
        self,
        *,
        system: str,
        prompt: str,
        response_model: type[BaseModel],
        history: Any = (),
        **_: Any,
    ) -> BaseModel:
        if response_model is FacetList:
            return FacetList(facets=["tracing", "edge cases", "reading", "applying"])
        if response_model in (IssuesVerdict, SubtopicVerdict, DifficultyVerdict):
            return verdict_for(response_model, *self.current, difficulty=Difficulty.MEDIUM)
        if response_model is GeneratabilityVerdict:
            return verdict_for(response_model, *self.current)
        blueprint_id = self._blueprint(prompt, response_model)
        draft = DRAFTS[blueprint_id](self.ids[blueprint_id], self.drafted[blueprint_id])
        self.drafted[blueprint_id] += 1
        self.current = self.ids[blueprint_id]
        return as_live(draft)


# -- answering ----------------------------------------------------------------------------------


def _right_answer(payload: dict[str, Any], content: dict[str, Any], response: str) -> str:
    """The right answer to the served question, written as the widget submits it, read
    against the options as the student sees them."""
    if response == "multiple_choice":
        key = content["options"][content["correct_option_index"]]
        return str(payload["options"].index(key))
    if response == "multiple_select":
        keys = {content["options"][i] for i in content["correct_option_indices"]}
        return ",".join(str(i) for i, text in enumerate(payload["options"]) if text in keys)
    if response == "numeric":
        return str(content["value"])
    if response == "ordering":
        return ",".join(content["correct_order"])
    if response == "code_editor":
        return content["reference_solution"]
    if response == "true_false":
        return "true" if content["correct_answer"] else "false"
    if response in ("short_text", "equation"):
        return str(content["expected"])
    raise AssertionError(f"no answer for {response}")


def _wrong_answer(payload: dict[str, Any], content: dict[str, Any], response: str) -> str:
    """A wrong answer and nothing else: a distractor, a half key, the buggy code unchanged."""
    if response == "multiple_choice":
        key = content["options"][content["correct_option_index"]]
        return str(next(i for i, text in enumerate(payload["options"]) if text != key))
    if response == "multiple_select":
        return _right_answer(payload, content, response).split(",")[0]
    if response == "numeric":
        return str(content["value"] + 1)
    if response == "ordering":
        order = content["correct_order"]
        return ",".join([order[1], order[0], *order[2:]])
    if response == "code_editor":
        return content["stimulus"]["source"]
    raise AssertionError(f"no wrong answer for {response}")


def _expected_mastery(row: Any, content: dict[str, Any], before: float, score: float) -> float:
    """What the engine should make of one answer: BKT weighed by the question's difficulty and
    its format's guess rate (ADR-098, ADR-099), held short of the ceiling below the hard band."""
    served = SimpleNamespace(
        blueprint_id=row.blueprint_id, question_type=row.question_type, content=content
    )
    params = bkt_parameters_for(row.difficulty, chance_of_guessing(served))  # type: ignore[arg-type]
    return hold_short_of_ceiling(before, update_mastery(before, score, params))


def _other_copies_keys(
    payload: dict[str, Any],
    content: dict[str, Any],
    stored: list[dict[str, Any]],
    response: str,
) -> list[str]:
    """Answers right for another copy of a programmatic question and not for the served one."""
    if response == "numeric":
        return [str(c["value"]) for c in stored if c["value"] != content["value"]]
    mine = content["options"][content["correct_option_index"]]
    keys = [c["options"][c["correct_option_index"]] for c in stored]
    return [
        str(payload["options"].index(key))
        for key in keys
        if key != mine and key in payload["options"]
    ]


#: Exact scores of :func:`_wrong_answer`: all-or-nothing graders, and the buggy code passing
#: one of its three tests.
WRONG_SCORE = {
    "multiple_choice": 0.0,
    "multiple_select": 0.0,
    "numeric": 0.0,
    "ordering": 0.0,
    "true_false": 0.0,
    "short_text": 0.0,
    "equation": 0.0,
    "code_editor": pytest.approx(100.0 / 3),
}


# -- the test -----------------------------------------------------------------------------------


@pytest.fixture
def factory(client: TestClient):
    """The app's session factory, over the schema the client's lifespan created."""
    return get_session_factory()


def _enrol(client: TestClient, name: str) -> int:
    enrolled = client.post(
        "/api/students", json={"display_name": name, "email": f"{name.lower()}@example.edu"}
    )
    assert enrolled.status_code == 201, enrolled.text
    client.headers[STUDENT_HEADER] = enrolled.json()["resume_token"]
    return enrolled.json()["id"]


def _start(client: TestClient, student_id: int, set_id: int, topic_id: int | None = None) -> int:
    body: dict[str, Any] = {"student_id": student_id, "set_version_id": set_id}
    if topic_id is not None:
        body["focus_topic_id"] = topic_id
    started = client.post("/api/training-sessions", json=body)
    assert started.status_code == 201, started.text
    return started.json()["id"]


def _answer(client: TestClient, attempt_id: int, answer: str) -> dict[str, Any]:
    response = client.post(f"/api/attempts/{attempt_id}/answer", json={"answer": answer})
    assert response.status_code == 200, response.text
    return response.json()


def test_a_new_cs_course_goes_from_design_to_graded_students_on_blueprints(
    client: TestClient, factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A cold sandboxed process can exceed the shipped program timeout on Windows.
    from app.config import get_settings

    monkeypatch.setenv("COMPUTED_FIGURE_TIMEOUT_SECONDS", "30")
    get_settings.cache_clear()

    # ---- 1. a brand-new course, through the API, with enough material to generate from ----
    created = client.post("/api/courses", json={"name": BRIEF.title, "subject": "custom"})
    assert created.status_code == 201, created.text
    course_id = created.json()["id"]
    assert set(BLUEPRINT_IDS) <= set(created.json()["allowed_blueprints"])
    headers = {"X-Course-Id": str(course_id)}
    with factory() as session:
        book = BookRepository(session).add(
            BookRow(title="Lecture notes", original_filename="notes.pdf", course_id=course_id)
        )
        ChunkRepository(session).add_version(
            book,
            [
                ChunkRow(
                    text="Stacks, queues, graphs, sorting, TCP and caches. "
                    * (approve.MIN_MATERIAL_CHARS // 40),
                    page_start=1,
                    page_end=1,
                )
            ],
        )
        session.commit()
        chunk_id = ChunkRepository(session).list_for_book(book.id)[0].id
        catalogue = design_catalogue(session, _profile(session, course_id))

    # ---- 2. course design: curriculum -> styles on eight blueprints -> approve ----
    design = design_curriculum(
        course_id=course_id, brief=BRIEF, draft_client=QueuedClient(CURRICULUM)
    )
    plan = {
        "reasoning": "One blueprint per skill.",
        "styles": [
            {"key": f"s{i}", "name": sub, "blueprint_id": bp, "summary": f"{sub}."}
            for i, (_, sub, bp) in enumerate(PLAN, start=1)
        ],
        "assignments": [
            {"subtopic": f"T{i}.S1", "styles": [f"s{i}"]} for i in range(1, len(PLAN) + 1)
        ],
    }
    planner = Planner(plan, RECIPES)
    suggest_styles(design, catalogue, client=planner)
    design = suggest_recipes(design, catalogue, client=planner)
    assert [s.blueprint_id for s in design.styles] == BLUEPRINT_IDS
    assert design.style_dropped == []

    queue = RecordingQueue()
    approved = approve.approve_design(
        design,
        session_factory=factory,
        style_client=StyleDrafter({bp: _style(bp) for bp in BLUEPRINT_IDS}),
        recipe_client=QueuedClient(RECIPE_DRAFT),
        queue=queue,
    )
    assert [(s.new, s.problem) for s in approved.styles] == [(True, None)] * len(PLAN)
    assert approved.material.ready and queue.submitted == ["run_round"]
    version_id = approved.curriculum_version_id
    with factory() as session:
        topic_of = {
            row.name: row.id
            for row in session.scalars(
                select(TopicRow).where(TopicRow.curriculum_version_id == version_id)
            )
        }
    subtopic_of = {s.name: s.subtopic_id for s in approved.subtopics}
    ids: dict[str, Ids] = {bp: (topic_of[t], [subtopic_of[s]]) for t, s, bp in PLAN}
    topic_of_blueprint = {bp: topic_of[t] for t, _, bp in PLAN}
    style_blueprint = {s.id: bp for s, bp in zip(approved.styles, BLUEPRINT_IDS, strict=True)}

    # ---- 3. round 1, as the queued job runs it, with the fake model ----
    # The new curriculum's subtopics have no evidence and the test has no embedder, so the
    # round grounds every target in the one imported chunk.
    monkeypatch.setattr(rounds, "default_embedder", lambda: None)
    monkeypatch.setattr(rounds, "_chunk_for", lambda *a, **k: chunk_id)
    model = RoundModel(ids)
    rounds.run_round(approved.generation_round_id, client=model, session_factory=factory)

    with factory() as session:
        round_row = session.get(GenerationRoundRow, approved.generation_round_id)
        assert round_row.status == RoundStatus.DONE, round_row.error
        assert round_row.requested == len(round_row.targets) >= len(PLAN)
        assert (round_row.produced, round_row.dropped) == (round_row.requested, 0)
        targeted = {style_blueprint[t["style_id"]] for t in round_row.targets}
        assert targeted == set(BLUEPRINT_IDS)  # round 1 gives every style a target
        questions = list(
            session.scalars(
                select(QuestionRow).where(QuestionRow.round_id == round_row.id)
                .order_by(QuestionRow.id)
            )
        )  # fmt: skip
        assert len(questions) == round_row.produced
        assert {q.blueprint_id for q in questions} == set(BLUEPRINT_IDS)
        copies: dict[int, list[dict[str, Any]]] = {}
        for row in questions:
            bp = get_blueprint(row.blueprint_id)
            assert row.status is QuestionStatus.VALIDATION_PASSED, (row.blueprint_id, row.status)
            assert style_blueprint[row.style_id] == row.blueprint_id
            assert row.target_subtopic_id in ids[row.blueprint_id][1]
            report = row.validation_report
            assert report is not None and all(c.passed for c in report.checks), report
            names = {c.name for c in report.checks}
            assert {"allowed_blueprint", "gradable"} <= names  # stage 1 and stage 3's grader
            # The four stages, re-run here on what was stored: stage 1 on the row, stages 2-4
            # on every copy a student can be served.
            question = Question.model_validate(row)
            assert [c for c in check_shared(question, session) if not c.passed] == []
            variants = list(
                session.scalars(
                    select(QuestionVariantRow)
                    .where(QuestionVariantRow.question_id == row.id)
                    .order_by(QuestionVariantRow.ordinal)
                )
            )
            served = [v.content for v in variants] if variants else [row.content]
            for content in served:
                failed = [c for c in content_checks(bp, content, row.tests) if not c.passed]
                assert failed == [], (row.blueprint_id, failed)
            if row.blueprint_id in PROGRAMMATIC:
                assert [v.ordinal for v in variants] == [0, 1, 2]
                assert row.figure_program and "program" not in row.content
                assert all(v.course_id == course_id for v in variants)
                contents = [v.content for v in variants]
                assert all(a != b for i, a in enumerate(contents) for b in contents[:i])
                # The row shows copy 0 (plus generation metadata).
                assert {k: row.content.get(k) for k in contents[0]} == contents[0]
                assert {"programmatic_program", "programmatic_copies_distinct"} <= names
            else:
                assert variants == []
            if bp.stimulus != "none":
                assert row.content["stimulus"]["kind"] == bp.stimulus
            copies[row.id] = served
        by_id = {row.id: row for row in questions}
        session.expunge_all()

    # ---- 4. the review queue: approve every question, programmatic copies shown ----
    approved_ids: list[int] = []
    after: int | None = None
    while True:
        params: dict[str, Any] = {"curriculum_version_id": version_id}
        if after is not None:
            params["after"] = after
        queued = client.get("/api/questions/review-queue", params=params, headers=headers)
        assert queued.status_code == 200, queued.text
        detail = queued.json()["question"]
        if detail is None:
            break
        question_id = detail["question"]["id"]
        blueprint_id = by_id[question_id].blueprint_id
        assert detail["question"]["blueprint_id"] == blueprint_id
        assert detail["validation_passed"] is True
        if blueprint_id in PROGRAMMATIC:
            assert [c["ordinal"] for c in detail["figure_copies"]] == [0, 1, 2]
            assert [c["content"] for c in detail["figure_copies"]] == copies[question_id]
        reviewed = client.post(
            f"/api/questions/{question_id}/review", json={"decision": "approve"}, headers=headers
        )
        assert reviewed.status_code == 201, reviewed.text
        approved_ids.append(question_id)
        after = question_id
    assert sorted(approved_ids) == sorted(by_id)
    with factory() as session:
        statuses = {session.get(QuestionRow, qid).status for qid in by_id}
    assert statuses == {QuestionStatus.APPROVED}

    synced = client.post(f"/api/question-sets/taxonomy/{version_id}/sync", headers=headers)
    assert synced.status_code == 201, synced.text
    set_id = synced.json()["id"]

    def served_content(payload: dict[str, Any]) -> dict[str, Any]:
        """The stored copy this attempt shows, found by its stimulus and prompt (a direct
        question has one); the payload must match exactly one copy."""
        stored = copies[payload["question_id"]]
        if len(stored) == 1:
            return stored[0]
        matches = [
            c
            for c in stored
            if c["stimulus"] == payload["stimulus"] and c["prompt"] == payload["prompt"]
        ]
        assert len(matches) == 1, "the served copy is not exactly one stored copy"
        return matches[0]

    # ---- 5a. adaptive: one student answers right and walks the whole curriculum ----
    ada = _enrol(client, "Ada")
    run_id = _start(client, ada, set_id)
    seen: Counter[str] = Counter()
    programmatic_copies_seen: dict[str, set[int]] = {bp: set() for bp in PROGRAMMATIC}
    for _ in range(200):
        served = client.get(f"/api/training-sessions/{run_id}/next")
        if served.status_code != 200:
            break
        payload = served.json()
        _assert_no_answer(payload)
        row = by_id[payload["question_id"]]
        bp = get_blueprint(row.blueprint_id)
        assert (payload["blueprint_id"], payload["response_type"]) == (bp.id, bp.response)
        content = served_content(payload)
        if bp.id in PROGRAMMATIC:
            programmatic_copies_seen[bp.id].add(copies[row.id].index(content))
        result = _answer(
            client, payload["attempt_id"], _right_answer(payload, content, bp.response)
        )
        assert result["score"] == 100.0, (bp.id, result)
        assert result["mastery_after"] > result["mastery_before"], (bp.id, result)
        assert result["mastery_after"] == pytest.approx(
            _expected_mastery(row, content, result["mastery_before"], 100.0)
        )
        seen[bp.id] += 1
    else:
        pytest.fail("the right-answering student never finished the curriculum")
    assert served.json()["error"]["code"] == "curriculum_completed", served.text
    assert set(seen) == set(BLUEPRINT_IDS)
    # More than one copy of a programmatic question reached the student across attempts.
    assert any(len(indices) > 1 for indices in programmatic_copies_seen.values())
    progress = client.get(f"/api/training-sessions/{run_id}/progress")
    assert progress.status_code == 200, progress.text
    mastery = {t["topic_id"]: t["p_known"] for t in progress.json()["topics"]}
    assert set(mastery) == set(topic_of.values())
    assert all(p >= TOPIC_ADVANCE_CEILING for p in mastery.values()), mastery
    assert progress.json()["average_score"] == 100.0

    # ---- 5b. adaptive: another student answers each topic wrong in a focused run ----
    grace = _enrol(client, "Grace")
    variant_checked = set()
    for blueprint_id in BLUEPRINT_IDS:
        run_id = _start(client, grace, set_id, topic_of_blueprint[blueprint_id])
        served = client.get(f"/api/training-sessions/{run_id}/next")
        assert served.status_code == 200, served.text
        payload = served.json()
        assert payload["blueprint_id"] == blueprint_id
        response = get_blueprint(blueprint_id).response
        content = served_content(payload)
        if blueprint_id in PROGRAMMATIC:
            # Variant-specific grading: another copy's answer, right for that copy, is wrong
            # here. A choice copy shows its own options, so the other copy's key is submitted
            # as the student would pick it here: by its text, where this copy lists it.
            # Which copy is served depends on the attempt id; a choice copy may not list any
            # other copy's key, and then only the plain wrong answer can be tried.
            others = _other_copies_keys(payload, content, copies[payload["question_id"]], response)
            if others:
                variant_checked.add(blueprint_id)
            wrong = others[0] if others else _wrong_answer(payload, content, response)
        else:
            wrong = _wrong_answer(payload, content, response)
        result = _answer(client, payload["attempt_id"], wrong)
        assert result["score"] == WRONG_SCORE[response], (blueprint_id, result)
        # BKT blends the two evidence outcomes by score (ADR-041): a zero lowers mastery; a
        # third of the tests is weak evidence the learning step can outweigh at low mastery.
        assert result["mastery_after"] == pytest.approx(
            _expected_mastery(
                by_id[payload["question_id"]], content, result["mastery_before"], result["score"]
            )
        )
        if result["score"] == 0.0:
            assert result["mastery_after"] < result["mastery_before"], (blueprint_id, result)
        else:
            assert result["mastery_after"] < _expected_mastery(
                by_id[payload["question_id"]], content, result["mastery_before"], 100.0
            )
        ended = client.post(f"/api/training-sessions/{run_id}/end")
        assert ended.status_code == 200, ended.text
    assert variant_checked, "no copy was graded against another copy's key"

    # ---- 6. static quiz: the direct questions, plus the responses the bank lacks ----
    direct = [by_id[qid] for qid in sorted(by_id) if by_id[qid].blueprint_id not in PROGRAMMATIC]
    first_of = {}
    for row in direct:
        first_of.setdefault(row.blueprint_id, row)
    extra = {case[0]: case for case in RESPONSE_CASES}
    quiz_items: list[tuple[str, int, dict[str, Any]]] = [
        (row.blueprint_id, row.target_subtopic_id, {"prompt": row.prompt, **row.content})
        for row in first_of.values()
    ] + [
        (bp, subtopic_of["TCP and UDP"], extra[bp][1])
        for bp in ("text_tf", "code_trace_text", "text_equation")
    ]
    refused = client.post(
        "/api/quizzes",
        json={
            "curriculum_version_id": version_id,
            "title": "Programmatic",
            "questions": [
                {
                    "subtopic_id": subtopic_of["LRU replacement"],
                    "blueprint_id": "prog_table_numeric",
                    "content": copies[next(q for q in by_id if by_id[q].blueprint_id
                                           == "prog_table_numeric")][0],
                }
            ],
        },
        headers=headers,
    )  # fmt: skip
    assert refused.status_code == 422, refused.text
    created_quiz = client.post(
        "/api/quizzes",
        json={
            "curriculum_version_id": version_id,
            "title": "Week 1",
            "questions": [
                {"subtopic_id": sub, "blueprint_id": bp, "content": content}
                for bp, sub, content in quiz_items
            ],
        },
        headers=headers,
    )
    assert created_quiz.status_code == 201, created_quiz.text
    quiz = created_quiz.json()
    assert [q["blueprint_id"] for q in quiz["questions"]] == [bp for bp, _, _ in quiz_items]
    published = client.post(f"/api/quizzes/{quiz['id']}/publish", headers=headers)
    assert published.status_code == 200, published.text

    marked_responses: set[str] = set()
    contents = {bp: content for bp, _, content in quiz_items}
    for topic_id in dict.fromkeys(topic_of_blueprint[bp] if bp in topic_of_blueprint
                                  else topic_of["Transport protocols"]
                                  for bp, _, _ in quiz_items):  # fmt: skip
        page = client.get(f"/api/student-quizzes/{quiz['id']}/topics/{topic_id}")
        assert page.status_code == 200, page.text
        for payload in page.json()["questions"]:
            _assert_no_answer(payload)
            bp = get_blueprint(payload["blueprint_id"])
            content = contents[bp.id]
            url = f"/api/student-quizzes/{quiz['id']}/questions/{payload['id']}/answer"
            right = (
                extra[bp.id][2]
                if bp.id in extra and bp.id not in first_of
                else _right_answer(payload, content, bp.response)
            )
            marked = client.post(url, json={"answer": right}).json()
            assert (marked["score"], marked["correct"]) == (100.0, True), (bp.id, marked)
            wrong = (
                extra[bp.id][3]
                if bp.id in extra and bp.id not in first_of
                else _wrong_answer(payload, content, bp.response)
            )
            marked = client.post(url, json={"answer": wrong}).json()
            assert marked["correct"] is False, (bp.id, marked)
            assert marked["score"] == WRONG_SCORE[bp.response], (bp.id, marked)
            marked_responses.add(bp.response)
    assert marked_responses == {
        "multiple_choice",
        "multiple_select",
        "true_false",
        "short_text",
        "numeric",
        "equation",
        "ordering",
        "code_editor",
    }


def _profile(session, course_id: int):
    from app.subjects import profile_for_course_id

    return profile_for_course_id(session, course_id)

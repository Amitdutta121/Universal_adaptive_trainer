"""bp4: blueprint styles, the course designer and approval for new courses (ADR-086). LLM faked.

Three CS course briefs go the whole way a new course goes through the Course Assistant: the
curriculum is drafted, styles are planned on blueprints the course allows, the design is
approved, each new style is drafted on its blueprint with two examples that pass the
blueprint's deterministic stages (code is really run), the setup is saved, and the first round
builds its specs with each style's ``blueprint_id``.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.course_design import design_catalogue, design_curriculum, suggest_recipes, suggest_styles
from app.curriculum.drafting import DraftBrief
from app.persistence.database import get_session_factory
from app.persistence.models import CourseRow, QuestionSetupRow
from app.styles.checks import check_example
from app.styles.drafting import StyleDraft, draft_style
from app.styles.library import styles_for
from app.styles.loader import dump_style, parse_style_text
from app.styles.schema import QuestionStyle
from app.subjects import profile_for_course_id
from tests.agent_support import PROFESSOR_ID
from tests.test_tutorial_generator import QueuedClient

# -- worked examples, in each blueprint's own fields ------------------------------------------

BFS_GRAPH = {
    "kind": "diagram",
    "source": 'flowchart LR\n  A["A"] --> B["B"]\n  A --> C["C"]\n  B --> D["D"]\n  C --> E["E"]',
    "alt": "A points to B and C; B points to D; C points to E.",
}

EXAMPLES: dict[str, list[dict[str, Any]]] = {
    # -- data structures and algorithms --
    "diagram_mcq": [
        {
            "prompt": "Breadth-first search starts at A and visits neighbours in label order. "
            "Which node is visited third?",
            "stimulus": BFS_GRAPH,
            "answer_fields": {"options": ["C", "D", "B", "E"], "correct_option_index": 0},
            "explanation": "BFS visits A, then its neighbours B and C, so C is third.",
        },
        {
            "prompt": "Breadth-first search starts at A and visits neighbours in label order. "
            "Which node is visited last?",
            "stimulus": BFS_GRAPH,
            "answer_fields": {"options": ["D", "E", "C", "B"], "correct_option_index": 1},
            "explanation": "The order is A, B, C, D, E, so E is last.",
        },
    ],
    "code_trace_mcq": [
        {
            "prompt": "What does the program print?",
            "stimulus": {
                "kind": "code",
                "source": "stack = []\nfor x in [3, 1, 4]:\n    stack.append(x)\n"
                "stack.pop()\nprint(stack[-1])\n",
            },
            "answer_fields": {"options": ["1", "4", "3"], "correct_option_index": 0},
            "explanation": "4 is popped, leaving 1 on top.",
        },
        {
            "prompt": "What does the program print?",
            "stimulus": {
                "kind": "code",
                "source": "from collections import deque\nq = deque([5, 6])\nq.append(7)\n"
                "q.popleft()\nprint(q[0])\n",
            },
            "answer_fields": {"options": ["5", "7", "6"], "correct_option_index": 2},
            "explanation": "5 leaves the front of the queue, so 6 is first.",
        },
    ],
    "table_numeric": [
        {
            "prompt": "The table lists how many comparisons each pass of a sort made. How many "
            "comparisons were made in total?",
            "stimulus": {
                "kind": "table",
                "columns": ["Pass", "Comparisons"],
                "rows": [["1", "4"], ["2", "3"], ["3", "2"], ["4", "1"]],
                "alt": "Passes 1 to 4 made 4, 3, 2 and 1 comparisons.",
            },
            "answer_fields": {"value": 10, "unit": "", "calculation": "4 + 3 + 2 + 1"},
            "explanation": "Add the comparisons of every pass.",
        },
        {
            "prompt": "The table lists the probes each lookup needed in a hash table. What is "
            "the average number of probes per lookup?",
            "stimulus": {
                "kind": "table",
                "columns": ["Lookup", "Probes"],
                "rows": [["k1", "1"], ["k2", "3"], ["k3", "2"]],
                "alt": "Lookups k1, k2 and k3 needed 1, 3 and 2 probes.",
            },
            "answer_fields": {"value": 2, "unit": "", "calculation": "(1 + 3 + 2) / 3"},
            "explanation": "Total probes divided by the number of lookups.",
        },
    ],
    # -- computer networks --
    "text_ordering": [
        {
            "prompt": "Put the steps of opening a TCP connection in order.",
            "answer_fields": {
                "blocks": [
                    {"id": "a", "text": "Client sends SYN"},
                    {"id": "b", "text": "Server replies SYN-ACK"},
                    {"id": "c", "text": "Client sends ACK"},
                ],
                "correct_order": ["a", "b", "c"],
            },
            "explanation": "The three-way handshake is SYN, SYN-ACK, ACK.",
        },
        {
            "prompt": "Put the steps of resolving a host name in order.",
            "answer_fields": {
                "blocks": [
                    {"id": "a", "text": "Check the local cache"},
                    {"id": "b", "text": "Ask the configured resolver"},
                    {"id": "c", "text": "Use the returned address"},
                ],
                "correct_order": ["a", "b", "c"],
            },
            "explanation": "A cached answer is used first; otherwise the resolver is asked.",
        },
    ],
    "prog_text_numeric": [
        {
            "prompt": "How many usable host addresses does a /26 subnet have?",
            "answer_fields": {"value": 62, "unit": "", "calculation": "2**(32-26) - 2"},
            "explanation": "Six host bits give 64 addresses, minus network and broadcast.",
        },
        {
            "prompt": "How many usable host addresses does a /28 subnet have?",
            "answer_fields": {"value": 14, "unit": "", "calculation": "2**(32-28) - 2"},
            "explanation": "Four host bits give 16 addresses, minus network and broadcast.",
        },
    ],
    "text_multi_select": [
        {
            "prompt": "Which of these protocols run over TCP?",
            "answer_fields": {
                "options": ["HTTP/1.1", "DNS over UDP", "SMTP", "RTP over UDP"],
                "correct_option_indices": [0, 2],
            },
            "explanation": "HTTP/1.1 and SMTP use TCP connections.",
        },
        {
            "prompt": "Which of these fields are in an IPv4 header?",
            "answer_fields": {
                "options": ["TTL", "Source port", "Protocol", "Sequence number"],
                "correct_option_indices": [0, 2],
            },
            "explanation": "Ports and sequence numbers belong to the transport layer.",
        },
    ],
    # -- intro python --
    "code_trace_text": [
        {
            "prompt": "What does the program print?",
            "stimulus": {"kind": "code", "source": "print(len('hello') * 2)\n"},
            "answer_fields": {"expected": "10"},
            "explanation": "len('hello') is 5, doubled is 10.",
        },
        {
            "prompt": "What does the program print?",
            "stimulus": {"kind": "code", "source": "print('ab' + 'cd'[1])\n"},
            "answer_fields": {"expected": "abd"},
            "explanation": "'cd'[1] is 'd'.",
        },
    ],
    "code_completion": [
        {
            "prompt": "Finish double(n) so it returns n times two.",
            "stimulus": {"kind": "code", "source": "def double(n):\n    ___\n"},
            "answer_fields": {
                "reference_solution": "def double(n):\n    return n * 2\n",
                "tests": [{"assert": "assert double(2) == 4"}, {"assert": "assert double(0) == 0"}],
            },
            "explanation": "Multiply the argument by two and return it.",
        },
        {
            "prompt": "Finish first(xs) so it returns the first item of a list.",
            "stimulus": {"kind": "code", "source": "def first(xs):\n    # TODO\n    pass\n"},
            "answer_fields": {
                "reference_solution": "def first(xs):\n    return xs[0]\n",
                "tests": [{"assert": "assert first([3, 4]) == 3"}],
            },
            "explanation": "Index 0 is the first item.",
        },
    ],
    "text_tf": [
        {
            "prompt": "True or false: a Python list can be changed in place.",
            "answer_fields": {"correct_answer": True},
            "explanation": "Lists are mutable.",
        },
        {
            "prompt": "True or false: a Python tuple can be changed in place.",
            "answer_fields": {"correct_answer": False},
            "explanation": "Tuples are immutable.",
        },
    ],
}

#: One course per CS area: (brief, curriculum, the styles the designer plans on blueprints).
COURSES = {
    "dsa": (
        DraftBrief(title="Data Structures and Algorithms", description="Stacks, queues, graphs."),
        {
            "label": "DSA",
            "topics": [
                {"name": "Linear structures", "subtopics": [{"name": "Stacks and queues"}]},
                {"name": "Graphs", "subtopics": [{"name": "Breadth-first search"}]},
                {"name": "Analysis", "subtopics": [{"name": "Counting operations"}]},
            ],
        },
        [
            ("s1", "Trace the traversal", "diagram_mcq", ["T2.S1"]),
            ("s2", "Predict the structure's output", "code_trace_mcq", ["T1.S1"]),
            ("s3", "Total the work", "table_numeric", ["T3.S1"]),
        ],
    ),
    "networks": (
        DraftBrief(title="Computer Networks", description="Transport, addressing, protocols."),
        {
            "label": "Networks",
            "topics": [
                {"name": "Transport", "subtopics": [{"name": "TCP connections"}]},
                {"name": "Addressing", "subtopics": [{"name": "Subnetting"}]},
                {"name": "Protocols", "subtopics": [{"name": "Application protocols"}]},
            ],
        },
        [
            ("s1", "Order the protocol steps", "text_ordering", ["T1.S1"]),
            ("s2", "Count the hosts", "prog_text_numeric", ["T2.S1"]),
            ("s3", "Pick every match", "text_multi_select", ["T3.S1"]),
        ],
    ),
    "intro_python": (
        DraftBrief(title="Intro to Python", description="First programs in Python."),
        {
            "label": "Intro Python",
            "topics": [
                {"name": "Expressions", "subtopics": [{"name": "Strings and numbers"}]},
                {"name": "Functions", "subtopics": [{"name": "Defining functions"}]},
                {"name": "Collections", "subtopics": [{"name": "Lists and tuples"}]},
            ],
        },
        [
            ("s1", "Predict the output", "code_trace_text", ["T1.S1"]),
            ("s2", "Complete the function", "code_completion", ["T2.S1"]),
            ("s3", "True or false on types", "text_tf", ["T3.S1"]),
        ],
    ),
}


def style_draft(blueprint_id: str, slug: str | None = None, **changes: Any) -> dict[str, Any]:
    """What the fake drafter writes for ``blueprint_id``: the style and its two examples."""
    return {
        "slug": slug or blueprint_id,
        "name": blueprint_id.replace("_", " ").capitalize(),
        "summary": "One way of asking.",
        "blueprint_id": blueprint_id,
        "difficulty_range": ["easy", "medium", "hard"],
        "checked_by": "Deterministic checks",
        "examples": EXAMPLES[blueprint_id],
        **changes,
    }


def blueprint_style(style_id: str, blueprint_id: str, subject: str) -> QuestionStyle:
    """A blueprint style as a library file would hold it."""
    data = style_draft(blueprint_id)
    data.pop("slug")
    return QuestionStyle.model_validate({**data, "id": style_id, "subject": subject})


class StyleDrafter:
    """Answers the style drafter with the draft for the blueprint the prompt fixes."""

    description = "fake/drafter"

    def __init__(self, overrides: dict[str, dict[str, Any]] | None = None) -> None:
        self.overrides = overrides or {}
        self.prompts: list[str] = []

    def complete_structured(
        self,
        *,
        system: str,
        prompt: str,
        response_model: type[BaseModel],
        history: tuple[tuple[str, str], ...] = (),
    ) -> BaseModel:
        assert response_model is StyleDraft
        self.prompts.append(prompt)
        # A repair carries the first prompt in its history.
        asked = " ".join([prompt, *(text for _, text in history)])
        match = re.search(r"Use exactly blueprint_id (\w+)\.", asked)
        assert match, "the course designer always fixes the blueprint"
        blueprint_id = match.group(1)
        return StyleDraft.model_validate(
            self.overrides.get(blueprint_id) or style_draft(blueprint_id)
        )


class Planner:
    def __init__(self, styles: dict, recipes: dict) -> None:
        self.replies = {"_StylePlan": styles, "_RecipePlan": recipes}
        self.prompts: dict[str, str] = {}

    def complete_structured(self, *, system, prompt, response_model, history=()):
        self.prompts[response_model.__name__] = prompt
        return response_model.model_validate(self.replies[response_model.__name__])


RECIPES = {
    "reasoning": "-",
    "recipes": [{"key": "r1", "name": "Worked example", "form": "markdown", "summary": "Read."}],
    "assignments": [],
}


class RecordingQueue:
    def __init__(self) -> None:
        self.submitted: list[str] = []

    def submit(self, func, /, *args, **kwargs) -> None:
        self.submitted.append(func.__name__)


@pytest.fixture
def db(client: TestClient) -> Iterator[None]:
    yield


def _new_course(client: TestClient, name: str) -> int:
    """A course made the way a professor makes one: through the create route."""
    created = client.post("/api/courses", json={"name": name, "subject": "custom"})
    assert created.status_code == 201, created.text
    return created.json()["id"]


# -- acceptance criterion 3: three CS briefs, end to end ----------------------------------------


@pytest.mark.parametrize("course", sorted(COURSES))
def test_a_new_cs_course_is_designed_and_approved_on_blueprints(
    client: TestClient, db, monkeypatch: pytest.MonkeyPatch, course: str
) -> None:
    from app.assessment.blueprints import offerable_blueprints
    from app.course_design import approve
    from app.generation import rounds
    from app.persistence.models import BookRow, ChunkRow
    from app.persistence.repositories import BookRepository, ChunkRepository
    from tests.test_experimental_recipes import DRAFT as RECIPE_DRAFT

    brief, curriculum, planned = COURSES[course]
    course_id = _new_course(client, brief.title)
    factory = get_session_factory()
    with factory() as session:
        # A new course enables every offerable blueprint.
        row = session.get(CourseRow, course_id)
        assert row.allowed_blueprints == [bp.id for bp in offerable_blueprints()]
        book = BookRepository(session).add(
            BookRow(title="Notes", original_filename="notes.pdf", course_id=course_id)
        )
        ChunkRepository(session).add_version(
            book,
            [ChunkRow(text="x" * (approve.MIN_MATERIAL_CHARS + 10), page_start=1, page_end=1)],
        )
        session.commit()
        catalogue = design_catalogue(session, profile_for_course_id(session, course_id))
    assert catalogue.styles == ()  # nothing legacy to reuse: every style will be a blueprint

    design = design_curriculum(
        course_id=course_id,
        brief=brief,
        draft_client=QueuedClient({"analysis": "-", "out_of_scope": [], **curriculum}),
    )
    plan = {
        "reasoning": "-",
        "styles": [
            {"key": key, "name": name, "blueprint_id": bp, "summary": f"{name}."}
            for key, name, bp, _ in planned
        ],
        "assignments": [
            {"subtopic": sub, "styles": [key]} for key, _, _, subs in planned for sub in subs
        ],
    }
    planner = Planner(plan, RECIPES)
    suggest_styles(design, catalogue, client=planner)
    design = suggest_recipes(design, catalogue, client=planner)

    assert [(s.blueprint_id, s.existing_id) for s in design.styles] == [
        (bp, None) for _, _, bp, _ in planned
    ]
    assert design.style_dropped == []
    # The designer was shown the blueprint catalog with when to use each and what it proves.
    style_prompt = planner.prompts["_StylePlan"]
    assert "# Blueprint ids this course allows" in style_prompt
    assert "- code_trace_mcq [code; code -> multiple_choice; direct]" in style_prompt

    # Approval drafts each new style on its blueprint, through the real drafter and checks.
    drafter = StyleDrafter()
    real_draft = approve.style_drafting.draft_style
    fixed: list[str | None] = []

    def drafting(*args, **kwargs):
        fixed.append(kwargs.get("blueprint_id"))
        return real_draft(*args, **kwargs)

    monkeypatch.setattr(approve.style_drafting, "draft_style", drafting)
    queue = RecordingQueue()
    approved = approve.approve_design(
        design,
        session_factory=factory,
        style_client=drafter,
        recipe_client=QueuedClient(RECIPE_DRAFT),
        queue=queue,
    )

    assert fixed == [bp for _, _, bp, _ in planned]
    assert [(s.new, s.problem) for s in approved.styles] == [(True, None)] * len(planned)
    for (_, _, blueprint_id, _), prompt in zip(planned, drafter.prompts, strict=True):
        assert f"Blueprint {blueprint_id} (" in prompt and "`answer_fields` (JSON Schema)" in prompt
    with factory() as session:
        saved = {s.id: s for s in styles_for(session, profile_for_course_id(session, course_id))}
        setup = session.get(QuestionSetupRow, approved.setup_id)
        setup_style_ids = {sid for ids in setup.approved_styles.values() for sid in ids}
    assert setup_style_ids == {s.id for s in approved.styles}
    for item, (_, _, blueprint_id, _) in zip(approved.styles, planned, strict=True):
        style = saved[item.id]
        assert style.blueprint_id == blueprint_id
        # Both examples pass the blueprint's four-stage deterministic validation.
        assert check_example(style, 0) == [] and check_example(style, 1) == []

    # Material is ready, so the first round started; its specs carry each style's blueprint.
    assert approved.generation_round_id is not None and queue.submitted == ["run_round"]
    specs: list[dict[str, Any]] = []

    def record_spec(session, **kwargs):
        specs.append(kwargs)
        raise rounds.InvalidQuestionSpecError("recorded", detail="test stops here")

    monkeypatch.setattr(rounds, "build_question_spec", record_spec)
    monkeypatch.setattr(rounds, "_lesson_supported", lambda *a, **k: (True, None))
    monkeypatch.setattr(rounds, "_chunk_for", lambda *a, **k: "chunk")
    monkeypatch.setattr(
        rounds, "assign_facets", lambda s, v, targets, **k: ([None] * len(targets), [])
    )
    rounds.run_round(
        approved.generation_round_id,
        client=QueuedClient(),
        embedder=None,
        session_factory=factory,
    )
    by_style = {item.id: bp for item, (_, _, bp, _) in zip(approved.styles, planned, strict=True)}
    assert specs, "the round built no spec"
    for spec in specs:
        assert spec["blueprint_id"] == by_style[spec["style_id"]]


# -- acceptance criterion 2: the blueprint boundary is enforced in code -------------------------


def test_the_designer_drops_unknown_and_disallowed_blueprints_with_a_note(db) -> None:
    from app.course_design import DesignCatalogue

    brief, curriculum, _ = COURSES["networks"]
    design = design_curriculum(
        course_id=None,
        brief=brief,
        draft_client=QueuedClient({"analysis": "-", "out_of_scope": [], **curriculum}),
    )
    plan = {
        "reasoning": "-",
        "styles": [
            {"key": "a", "name": "Order it", "blueprint_id": "text_ordering", "summary": "-"},
            {"key": "b", "name": "Essay", "blueprint_id": "essay", "summary": "-"},
            {"key": "c", "name": "Chart it", "blueprint_id": "chart_mcq", "summary": "-"},
        ],
        "assignments": [{"subtopic": "T1.S1", "styles": ["a", "b", "c"]}],
    }
    catalogue = DesignCatalogue(allowed_blueprints=("text_ordering", "text_mcq"))

    planned = suggest_styles(design, catalogue, client=Planner(plan, RECIPES))

    assert [s.blueprint_id for s in planned.styles] == ["text_ordering"]
    assert planned.style_dropped == [
        "Essay: blueprint 'essay' is not a registered blueprint (one of: text_mcq, "
        "text_ordering), so it was left out.",
        "Chart it: blueprint 'chart_mcq' is not enabled for this course (one of: text_mcq, "
        "text_ordering), so it was left out.",
    ]


# -- acceptance criterion 4: an execution-verified example must agree with its code -------------


def _trace_mcq_with_wrong_key() -> dict[str, Any]:
    wrong = {**EXAMPLES["code_trace_mcq"][0]}
    wrong["answer_fields"] = {"options": ["1", "4", "3"], "correct_option_index": 1}  # prints 1
    return wrong


def test_a_code_trace_mcq_example_whose_code_prints_another_option_is_rejected() -> None:
    style = blueprint_style("c1.trace", "code_trace_mcq", "custom:1")
    bad = style.model_copy(
        update={"examples": (QuestionStyle.model_validate(
            {**style.model_dump(), "examples": [_trace_mcq_with_wrong_key()] * 2}
        ).examples[0], style.examples[1])}
    )  # fmt: skip

    assert check_example(style, 0) == []
    problems = check_example(bad, 0)
    assert any("code_trace_key_verified" in p and "the code prints '1'" in p for p in problems), (
        problems
    )
    assert any("code_trace_no_distractor_collision" in p for p in problems)


def test_the_drafter_refuses_a_code_trace_mcq_draft_whose_key_is_not_printed(db) -> None:
    with get_session_factory()() as session:
        course = CourseRow(name="DSA", subject="custom", owner_id=PROFESSOR_ID)
        session.add(course)
        session.commit()
        profile = profile_for_course_id(session, course.id)
        wrong = style_draft("code_trace_mcq", examples=[_trace_mcq_with_wrong_key()] * 2)
        drafter = StyleDrafter({"code_trace_mcq": wrong})

        result = draft_style(
            session, profile, drafter, "Predict the stack.", blueprint_id="code_trace_mcq"
        )

    assert len(drafter.prompts) == 2  # one repair naming the stdout mismatch
    assert "the code prints '1'" in drafter.prompts[1]
    assert result.problems and any("code_trace_key_verified" in p for p in result.problems)


# -- the style file round-trips with its blueprint ----------------------------------------------


def test_a_blueprint_style_round_trips_through_its_yaml_without_a_question_type() -> None:
    style = blueprint_style("c1.read_table", "table_numeric", "custom:1")

    text = dump_style(style)

    assert "question_type" not in yaml.safe_load(text)
    # The API (style cards) gets the blueprint's response; a style file never stores it.
    assert style.response_type == "numeric"
    assert style.model_dump(mode="json")["response_type"] == "numeric"
    assert "response_type" not in yaml.safe_load(text)
    again = parse_style_text(text, "custom:1", source="t")
    assert again == style
    assert again.question_type is not None and again.question_type.value == "numeric_response"
    with pytest.raises(ValueError, match="not registered"):
        QuestionStyle.model_validate({**style.model_dump(), "blueprint_id": "essay"})


# -- a new Intro Python course: library styles, code wording, a failed draft ---------------------


def test_a_new_course_with_code_blueprints_gets_code_wording_whatever_its_types(
    client: TestClient, db
) -> None:
    """``has_code_types`` gates the generator's and judges' code wording (programs, tests): a
    new course enabling the code blueprints has it even when its legacy types run no code."""
    created = client.post(
        "/api/courses",
        json={"name": "DSA", "subject": "custom", "question_types": ["multiple_choice"]},
    )
    assert created.status_code == 201, created.text
    with get_session_factory()() as session:
        profile = profile_for_course_id(session, created.json()["id"])
        row = session.get(CourseRow, created.json()["id"])
        row.allowed_blueprints = ["text_mcq", "table_numeric"]
        session.commit()
        narrowed = profile_for_course_id(session, row.id)

    assert profile.has_code_types and profile.code_language == "Python"
    assert {"numeric_response", "multiple_choice"} <= profile.type_ids
    assert not narrowed.has_code_types  # no code blueprint enabled
    assert "numeric_response" in narrowed.type_ids  # so the generator is told about LaTeX


def test_a_new_intro_python_course_drafts_blueprint_styles_beside_its_legacy_library(
    client: TestClient, db
) -> None:
    """The preset ships legacy styles; the drafter must not be shown them as the shape to copy,
    and approval saves the new blueprint styles under the library's prefix. A style the
    provider cannot draft is reported; the rest of the design is still saved."""
    from app.course_design import approve
    from app.errors import LLMRequestError
    from tests.test_experimental_recipes import DRAFT as RECIPE_DRAFT

    created = client.post("/api/courses", json={"name": "Intro", "subject": "intro_python"})
    assert created.status_code == 201, created.text
    course_id = created.json()["id"]
    factory = get_session_factory()
    with factory() as session:
        profile = profile_for_course_id(session, course_id)
        catalogue = design_catalogue(session, profile)
    assert profile.has_code_types and catalogue.styles == ()

    brief, curriculum, planned = COURSES["intro_python"]
    design = design_curriculum(
        course_id=course_id,
        brief=brief,
        draft_client=QueuedClient({"analysis": "-", "out_of_scope": [], **curriculum}),
    )
    plan = {
        "reasoning": "-",
        "styles": [
            {"key": key, "name": name, "blueprint_id": bp, "summary": f"{name}."}
            for key, name, bp, _ in planned
        ],
        "assignments": [
            {"subtopic": sub, "styles": [key]} for key, _, _, subs in planned for sub in subs
        ],
    }
    planner = Planner(plan, RECIPES)
    suggest_styles(design, catalogue, client=planner)
    design = suggest_recipes(design, catalogue, client=planner)

    class FlakyDrafter(StyleDrafter):
        def complete_structured(self, **kwargs):
            if "Use exactly blueprint_id code_completion." in kwargs["prompt"]:
                raise LLMRequestError("The model provider failed.", detail="503 from provider")
            return super().complete_structured(**kwargs)

    drafter = FlakyDrafter()
    approved = approve.approve_design(
        design,
        session_factory=factory,
        style_client=drafter,
        recipe_client=QueuedClient(RECIPE_DRAFT),
        queue=RecordingQueue(),
    )

    # The legacy library's YAML (question_type, options, solution) is never shown as a shape.
    assert drafter.prompts and all("question_type:" not in p for p in drafter.prompts)
    outcome = {s.name: (s.id, s.problem) for s in approved.styles}
    assert outcome["Complete the function"] == (None, "503 from provider")
    saved = [s for s in approved.styles if s.id]
    assert len(saved) == 2 and all(s.id.startswith("py.") for s in saved)
    assert approved.setup_id is not None
    with factory() as session:
        library = {s.id: s for s in styles_for(session, profile_for_course_id(session, course_id))}
    assert all(library[s.id].blueprint_id for s in saved)


def test_course_overview_names_the_blueprints_of_a_new_course(client: TestClient, db) -> None:
    from app.assessment.blueprints import offerable_blueprints
    from tests.agent_support import result_of, run

    created = client.post("/api/courses", json={"name": "Nets", "subject": "custom"})
    overview = result_of(
        run(("course_overview", {}), course_id=created.json()["id"]).all_messages(),
        "course_overview",
    )
    assert [b["id"] for b in overview.blueprints] == [bp.id for bp in offerable_blueprints()]
    assert {"id": "code_trace_mcq", "label": "Predict the output (choice)"} in overview.blueprints

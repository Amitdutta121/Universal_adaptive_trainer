"""bp3: programmatic blueprints -- ``generate(seed)`` writes K copies of any stimulus (ADR-086).

The model is faked; the programs really run through the local sandboxed executor, and every
copy goes through the blueprint's composed draft model and the full four-stage validator.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from llm_fakes import SequencedDraftClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_figure_styles import figure_course

from app.assessment.blueprints import get_blueprint
from app.config import get_settings
from app.domain.enums import Difficulty, QuestionStatus
from app.errors import DomainRuleError
from app.generation.programmatic import (
    MAX_PROGRAM_ATTEMPTS,
    ProgramDraft,
    generate_programmatic_question,
    program_instructions,
    regenerate_copy,
)
from app.generation.service import GenerationService
from app.generation.spec import build_question_spec
from app.persistence.models import QuestionRow, QuestionVariantRow
from app.stimuli.storage import read_svg

#: Randomised subnet sizing: no stimulus, a numeric key computed from the seed.
PROG_TEXT_NUMERIC = """\
import json


def generate(seed):
    prefix = 20 + seed
    hosts = 2 ** (32 - prefix) - 2
    print(json.dumps({
        "prompt": "How many usable host addresses does a /" + str(prefix) + " IPv4 network have?",
        "value": hosts,
        "unit": "",
        "calculation": "2**(32-" + str(prefix) + ") - 2",
        "explanation": "Host bits are 32 minus the prefix; drop network and broadcast.",
    }))
"""

#: A weighted graph in Mermaid, Dijkstra from A to E, and a choice key computed from it.
PROG_DIAGRAM_MCQ = """\
import heapq
import json
import random


def generate(seed):
    rng = random.Random(seed)
    nodes = ["A", "B", "C", "D", "E"]
    edges = {}
    for i in range(4):
        edges[(nodes[i], nodes[i + 1])] = rng.randint(1, 9)
    for a, b in (("A", "C"), ("B", "D"), ("C", "E")):
        edges[(a, b)] = rng.randint(2, 15)
    graph = {node: [] for node in nodes}
    for (u, v), w in edges.items():
        graph[u].append((v, w))
    dist = {"A": 0}
    heap = [(0, "A")]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist.get(u, 10**9):
            continue
        for v, w in graph[u]:
            if d + w < dist.get(v, 10**9):
                dist[v] = d + w
                heapq.heappush(heap, (d + w, v))
    best = dist["E"]
    source = "\\n".join(
        ["flowchart LR"] + [f"    {u} -->|{w}| {v}" for (u, v), w in sorted(edges.items())]
    )
    alt = "Weighted directed graph: " + ", ".join(
        f"{u} to {v} costs {w}" for (u, v), w in sorted(edges.items())
    )
    print(json.dumps({
        "prompt": "What is the cost of the cheapest path from A to E in the graph?",
        "stimulus": {"kind": "diagram", "source": source, "alt": alt, "caption": ""},
        "options": [str(best), str(best + 1), str(best + 3), str(best + 6)],
        "correct_option_index": 0,
        "explanation": "Run Dijkstra's algorithm from A and read the distance to E.",
    }))
"""

#: An LRU cache trace table and its hit count.
PROG_TABLE_NUMERIC = """\
import json
import random


def generate(seed):
    rng = random.Random(seed)
    accesses = [rng.choice("PQRS") for _ in range(8)]
    cache, hits = [], 0
    for block in accesses:
        if block in cache:
            hits += 1
            cache.remove(block)
        elif len(cache) == 2:
            cache.pop(0)
        cache.append(block)
    print(json.dumps({
        "prompt": "An LRU cache holding two blocks starts empty. How many accesses in the "
        "table are hits?",
        "stimulus": {
            "kind": "table",
            "columns": ["step", "block"],
            "rows": [[str(i + 1), b] for i, b in enumerate(accesses)],
            "alt": "Access sequence: " + ", ".join(accesses),
            "caption": "",
        },
        "value": hits,
        "unit": "",
        "absolute_tolerance": 0.5,
        "calculation": str(hits),
        "explanation": "Simulate the cache, evicting the least recently used block.",
    }))
"""

#: A matplotlib bar chart as SVG and the tallest bar's value.
PROG_SVG_NUMERIC = """\
import io
import json
import random

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def generate(seed):
    rng = random.Random(seed)
    names = ["P", "Q", "R", "S"]
    heights = rng.sample(range(10, 60), 4)
    fig, ax = plt.subplots(figsize=(3, 2))
    ax.bar(names, heights)
    ax.set_xlabel("server")
    ax.set_ylabel("requests")
    buffer = io.StringIO()
    fig.savefig(buffer, format="svg")
    plt.close(fig)
    top = max(heights)
    print(json.dumps({
        "prompt": "Read the chart: how many requests did the busiest server handle?",
        "stimulus": {
            "kind": "svg",
            "svg": buffer.getvalue(),
            "alt": "Bar chart of requests per server: "
            + ", ".join(f"{n} {h}" for n, h in zip(names, heights)),
            "caption": "",
        },
        "value": top,
        "unit": "",
        "calculation": str(top),
        "explanation": "The tallest bar is the busiest server.",
    }))
"""

#: Ignores its seed: every copy is the same question.
SAME_EVERY_SEED = """\
import json


def generate(seed):
    print(json.dumps({
        "prompt": "How many usable host addresses does a /24 IPv4 network have?",
        "value": 254,
        "unit": "",
        "calculation": "2**8 - 2",
        "explanation": "Eight host bits, minus network and broadcast.",
    }))
"""


@pytest.fixture
def env(session: Session, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    # Importing matplotlib in a fresh sandboxed process can exceed the shipped 5 s on a cold
    # Windows disk; the limit itself is not under test here.
    monkeypatch.setenv("COMPUTED_FIGURE_TIMEOUT_SECONDS", "30")
    get_settings.cache_clear()
    return figure_course(session, subject="custom", name="Course", question_types=[])


def _spec(session: Session, env: SimpleNamespace, blueprint_id: str, **round_fields):
    return build_question_spec(
        session,
        curriculum_version_id=env.version.id,
        difficulty=Difficulty.MEDIUM,
        source_chunk_ids=[env.chunk_id],
        blueprint_id=blueprint_id,
        **round_fields,
    )


def _client(env: SimpleNamespace, *programs: str) -> SequencedDraftClient:
    drafts = [
        ProgramDraft(topic_id=env.topic.id, subtopic_ids=[env.subtopic.id], program=program)
        for program in programs
    ]
    return SequencedDraftClient(drafts=drafts, difficulty=Difficulty.MEDIUM)


def _generate(session: Session, env: SimpleNamespace, blueprint_id: str, *programs: str):
    client = _client(env, *programs)
    result = generate_programmatic_question(
        session,
        _spec(session, env, blueprint_id),
        version=env.version,
        system="system",
        prompt="prompt",
        client=client,
        sources=[{"chunk_id": env.chunk_id, "citation": "notes"}],
    )
    return result, client


def _counts(session: Session) -> tuple[int, int]:
    return (
        session.scalar(select(func.count()).select_from(QuestionRow)),
        session.scalar(select(func.count()).select_from(QuestionVariantRow)),
    )


def _assert_stored(result, blueprint_id: str) -> QuestionRow:
    assert result.problems == []
    row = result.row
    assert row is not None
    assert row.blueprint_id == blueprint_id
    assert row.status is QuestionStatus.VALIDATION_PASSED
    assert [v.ordinal for v in result.variants] == [0, 1, 2]
    contents = [v.content for v in result.variants]
    assert all(a != b for i, a in enumerate(contents) for b in contents[:i])
    assert "program" not in row.content and row.figure_program
    names = {check.name for check in row.validation_report.checks if check.passed}
    assert {"programmatic_program", "programmatic_copies_distinct", "gradable"} <= names
    return row


def test_prog_text_numeric_makes_k_distinct_copies_without_a_stimulus(
    session: Session, env: SimpleNamespace
) -> None:
    result, _ = _generate(session, env, "prog_text_numeric", PROG_TEXT_NUMERIC)

    row = _assert_stored(result, "prog_text_numeric")
    assert [v.content["value"] for v in result.variants] == [2046, 1022, 510]
    assert all("stimulus" not in v.content for v in result.variants)
    assert row.content["value"] == 2046


def test_prog_diagram_mcq_computes_its_key_from_the_mermaid_graph(
    session: Session, env: SimpleNamespace
) -> None:
    result, _ = _generate(session, env, "prog_diagram_mcq", PROG_DIAGRAM_MCQ)

    row = _assert_stored(result, "prog_diagram_mcq")
    for variant in result.variants:
        content = variant.content
        assert content["stimulus"]["kind"] == "diagram"
        assert content["stimulus"]["source"].startswith("flowchart LR")
        key = content["options"][content["correct_option_index"]]
        assert key == min(content["options"], key=int)
    checks = {check.name: check.passed for check in row.validation_report.checks}
    assert checks["stimulus_diagram_valid"] is True


def test_prog_table_numeric_emits_tables_with_computed_keys(
    session: Session, env: SimpleNamespace
) -> None:
    result, _ = _generate(session, env, "prog_table_numeric", PROG_TABLE_NUMERIC)

    row = _assert_stored(result, "prog_table_numeric")
    for variant in result.variants:
        table = variant.content["stimulus"]
        assert table["kind"] == "table" and len(table["rows"]) == 8
        assert variant.content["calculation"] == str(int(variant.content["value"]))
    checks = {check.name: check.passed for check in row.validation_report.checks}
    assert checks["stimulus_table_valid"] is True


def test_prog_svg_numeric_stores_the_svg_as_a_file_and_only_its_key(
    session: Session, env: SimpleNamespace
) -> None:
    result, _ = _generate(session, env, "prog_svg_numeric", PROG_SVG_NUMERIC)

    row = _assert_stored(result, "prog_svg_numeric")
    for variant in result.variants:
        stimulus = variant.content["stimulus"]
        assert set(stimulus) == {"kind", "file", "alt", "caption"}
        assert stimulus["file"].startswith(f"{env.course.id}/")
        assert read_svg(stimulus["file"]).lstrip().startswith((b"<?xml", b"<svg"))
        assert "<svg" not in str(variant.content)
    assert row.content["stimulus"] == result.variants[0].content["stimulus"]


def test_a_program_that_ignores_its_seed_is_rejected_and_stores_nothing(
    session: Session, env: SimpleNamespace
) -> None:
    result, client = _generate(session, env, "prog_text_numeric", SAME_EVERY_SEED)

    assert result.row is None
    assert len(result.attempts) == MAX_PROGRAM_ATTEMPTS
    failed = {check.name: check for check in result.attempts[0].failed_checks}
    assert "seed 2 repeats seed 1" in failed["programmatic_copies_distinct"].evidence
    assert "copies vary by seed" in client.generation_calls[1]["prompt"]
    assert _counts(session) == (0, 0)


#: Copy 0 is right; seed 3's key disagrees with its own calculation.
WRONG_ON_LAST_SEED = PROG_TEXT_NUMERIC.replace(
    '"value": hosts,', '"value": hosts + (100 if seed == 3 else 0),'
)


def test_every_copy_is_validated_not_only_copy_0(session: Session, env: SimpleNamespace) -> None:
    result, client = _generate(session, env, "prog_text_numeric", WRONG_ON_LAST_SEED)

    assert result.row is None
    failed = [
        check
        for check in result.attempts[0].failed_checks
        if check.name == "numeric_value_matches_calculation"
    ]
    assert len(failed) == 1 and failed[0].detail.startswith("seed 3: ")
    # The deterministic evidence for the bad copy reaches the repair prompt.
    assert "seed 3: " in client.generation_calls[1]["prompt"]
    assert "gives 510" in client.generation_calls[1]["prompt"]
    assert _counts(session) == (0, 0)


def test_a_crashing_program_is_repaired_once_with_its_error(
    session: Session, env: SimpleNamespace
) -> None:
    crashes = "def generate(seed):\n    raise ValueError('no data for this seed')\n"
    result, client = _generate(session, env, "prog_text_numeric", crashes, PROG_TEXT_NUMERIC)

    _assert_stored(result, "prog_text_numeric")
    assert len(result.attempts) == 2
    assert "no data for this seed" in client.generation_calls[1]["prompt"]


def test_the_program_contract_matches_the_blueprint_stimulus() -> None:
    svg = program_instructions(get_blueprint("prog_svg_numeric"))
    assert '"svg": <the SVG text>' in svg and '"file"' not in svg
    table = program_instructions(get_blueprint("prog_table_numeric"))
    assert '"kind": "table"' in table and '"columns"' in table
    none = program_instructions(get_blueprint("prog_text_numeric"))
    assert "Print no `stimulus`" in none and '"stimulus"' not in none


def test_regenerate_copy_replaces_one_copy_of_any_programmatic_blueprint(
    session: Session, env: SimpleNamespace
) -> None:
    result, _ = _generate(session, env, "prog_table_numeric", PROG_TABLE_NUMERIC)
    row = result.row
    before = {v.ordinal: (v.seed, v.content) for v in result.variants}

    replaced = regenerate_copy(session, row.id, 1)
    assert replaced.seed == 4
    assert replaced.content != before[1][1]
    first = regenerate_copy(session, row.id, 0)
    assert first.seed == 5
    assert row.content["stimulus"] == first.content["stimulus"]
    assert row.prompt == first.prompt


def test_regenerate_copy_refuses_a_direct_question(session: Session, env: SimpleNamespace) -> None:
    result, _ = _generate(session, env, "prog_text_numeric", PROG_TEXT_NUMERIC)
    row = result.row
    row.blueprint_id = "text_numeric"
    session.flush()

    with pytest.raises(DomainRuleError):
        regenerate_copy(session, row.id, 1)


def test_a_round_dispatches_a_programmatic_blueprint_to_its_program(
    session: Session, env: SimpleNamespace
) -> None:
    spec = _spec(session, env, "prog_text_numeric", target_subtopic_id=env.subtopic.id)
    client = _client(env, PROG_TEXT_NUMERIC)

    row = GenerationService(session, client=client).generate_round_question(
        spec, version=env.version, round_id=None
    )

    assert row is not None and row.blueprint_id == "prog_text_numeric"
    assert row.target_subtopic_id == env.subtopic.id
    assert _counts(session) == (1, 3)
    assert "generate(seed)" in client.generation_calls[0]["prompt"]


def test_copies_sharing_a_prompt_do_not_share_an_answer_position() -> None:
    from app.generation.schemas import shuffle_choice_content

    positions = {
        shuffle_choice_content(
            {
                "prompt": "Which node does BFS visit last?",
                "stimulus": {"kind": "diagram", "source": f"graph TD; A-->B{seed}"},
                "options": ["right", "w1", "w2", "w3"],
                "correct_option_index": 0,
            }
        )["correct_option_index"]
        for seed in range(12)
    }
    assert len(positions) > 1

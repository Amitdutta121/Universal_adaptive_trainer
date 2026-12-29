"""What the generator and its checks know about a question's source and form.

Each rule here closes a gap where the generator had to guess: a chunk cut mid-definition,
a target whose source does not teach it, a figure that only repeats the shown code.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import book_documents as docs
from sqlalchemy.orm import Session

from app.domain.enums import JudgeMetricId
from app.evaluation.prompts import JudgeContext, build_user_prompt
from app.generation.principles import common_system
from app.generation.prompts import FIGURE_RULES, FIGURE_WITH_CODE_RULE, figure_rules
from app.ingestion.retrieval import SourceRetrieval
from app.persistence.repositories import ChunkRepository
from app.subjects import PYTHON_PROFILE, profile_for


def test_grounding_text_is_the_chunk_with_its_neighbours(session: Session) -> None:
    book = docs.chunked_book(session, docs.think_python())
    session.commit()
    chunks = ChunkRepository(session).list_for_book(book.id)
    assert len(chunks) >= 3
    retrieval = SourceRetrieval(session)

    chunk, text = retrieval.grounding(chunks[1].id)
    assert chunk.id == chunks[1].id
    assert text == "\n\n".join(row.text for row in chunks[:3])

    _, first = retrieval.grounding(chunks[0].id)
    assert first == "\n\n".join(row.text for row in chunks[:2])


def test_the_generator_is_told_the_section_is_an_excerpt() -> None:
    no_code = profile_for(
        SimpleNamespace(name="ML", subject="ml_llms", question_types=["multiple_choice"])
    )
    for profile in (PYTHON_PROFILE, no_code):
        text = " ".join(common_system(profile).split())
        assert "the section is only an excerpt" in text
        assert "anything in it the student cannot see" in text


def _generatability(target: str | None) -> dict[str, object]:
    context = JudgeContext(
        question_artifact={},
        source_sections=[{"citation": "c", "text": "t"}],
        taxonomy=[],
        claimed_taxonomy={},
        requested_difficulty="easy",
        requested_question_type="multiple_choice",
        requested_target=target,
    )
    return json.loads(build_user_prompt(JudgeMetricId.GENERATABILITY, context))


def test_generatability_sees_the_target_skill_only_when_there_is_one() -> None:
    assert _generatability("Path smoothing -- facet: line of sight")["requested_target"] == (
        "Path smoothing -- facet: line of sight"
    )
    assert "requested_target" not in _generatability(None)


def test_a_figure_beside_shown_code_only_illustrates_it() -> None:
    plain = figure_rules("diagram")
    with_code = figure_rules("diagram", shows_code=True)
    assert f"- {FIGURE_RULES[0]}" in plain
    assert f"- {FIGURE_RULES[0]}" not in with_code
    assert f"- {FIGURE_WITH_CODE_RULE}" in with_code
    assert with_code[2:] == plain[2:]

"""bp2: dedup compares a blueprint question's stimulus (ADR-086).

Many blueprint questions share one stem ("What does the table show at step 3?"); only their
table, diagram or code tells them apart, so the compared text includes
``stimulus_as_text(content["stimulus"])``. Embedders are fakes; no model is called.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

import pytest
from sqlalchemy.orm import Session

from app.domain.enums import QuestionStatus
from app.persistence.models import QuestionRow
from app.retrieval.duplicates import DuplicateChecker, embed_text, text_hash

STEM = "Which value is reached after the last step?"


def _table(*rows: tuple[str, str]) -> dict:
    return {"kind": "table", "columns": ["step", "value"], "rows": [list(r) for r in rows],
            "alt": "Steps and values."}  # fmt: skip


def _diagram(source: str) -> dict:
    return {"kind": "diagram", "source": source, "alt": "A small graph."}


def _code(source: str) -> dict:
    return {"kind": "code", "language": "python", "source": source}


PAIRS = {
    "table": (_table(("1", "alpha"), ("2", "beta")), _table(("1", "gamma"), ("2", "delta"))),
    "diagram": (
        _diagram("flowchart LR\n  alpha --> beta"),
        _diagram("flowchart LR\n  gamma --> delta"),
    ),
    "code": (_code("alpha = 1\nprint(alpha)"), _code("gamma = 2\nprint(gamma)")),
}


class WordEmbedder:
    """Bag of words over a fixed vocabulary: the stem's words plus the stimuli's markers."""

    model = "word-test-v1"
    VOCAB = ("value", "step", "last", "alpha", "beta", "gamma", "delta")

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            tokens = re.findall(r"[a-z]+", text.lower())
            vectors.append([float(tokens.count(word)) for word in self.VOCAB])
        return vectors


def _row(session: Session, content: dict) -> QuestionRow:
    row = QuestionRow(
        prompt=STEM,
        topic_id=1,
        status=QuestionStatus.VALIDATION_PASSED,
        content=content,
        blueprint_id="table_mcq",
        generator_name="test-gen",
        generator_version="1",
    )
    session.add(row)
    session.commit()
    return row


@pytest.mark.parametrize("kind", sorted(PAIRS))
def test_same_prompt_with_a_different_stimulus_embeds_differently(kind: str) -> None:
    first, second = PAIRS[kind]
    one, two = embed_text(STEM, {"stimulus": first}), embed_text(STEM, {"stimulus": second})

    assert one != two and text_hash(one) != text_hash(two)
    assert one.startswith(STEM) and two.startswith(STEM)
    (vector_one, vector_two) = WordEmbedder().embed([one, two])
    assert vector_one != vector_two


@pytest.mark.parametrize("kind", sorted(PAIRS))
def test_same_prompt_with_a_different_stimulus_is_not_a_duplicate(
    session: Session, kind: str
) -> None:
    first, second = PAIRS[kind]
    _row(session, {"stimulus": first})

    matches = DuplicateChecker(session, WordEmbedder()).similar(
        topic_id=1, prompt=STEM, content={"stimulus": second}
    )

    assert [match for match in matches if match.duplicate] == []


def test_same_prompt_and_same_stimulus_is_an_exact_duplicate(session: Session) -> None:
    stimulus = PAIRS["table"][0]
    existing = _row(session, {"stimulus": stimulus})

    (match,) = DuplicateChecker(session, WordEmbedder()).similar(
        topic_id=1, prompt=STEM, content={"stimulus": stimulus}
    )

    assert (match.question_id, match.exact, match.duplicate) == (existing.id, True, True)
    assert "| 1 | alpha |" in match.text


def test_a_question_without_a_stimulus_compares_on_the_same_text_as_before() -> None:
    assert embed_text(STEM, {"options": ["a", "b"]}) == f"{STEM}\na\nb"

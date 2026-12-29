"""Live chunk choice: a least-recently-used weighted draw over a subtopic's top hits."""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass

from sqlalchemy.orm import Session
from test_adaptive_service import _bank

from app.domain.enums import Difficulty, QuestionStatus, QuestionType, RoundStatus
from app.generation import live
from app.generation.rounds import _chunk_for
from app.persistence.models import (
    CurriculumVersionRow,
    LiveQuestionJobRow,
    QuestionRow,
    StudentAttemptRow,
)

HITS = [("c1", 0.90), ("c2", 0.86), ("c3", 0.82), ("c4", 0.78), ("low", 0.10)]


@dataclass
class _Hit:
    chunk_id: str
    score: float


class FakeRetriever:
    """Returns the same ranked hits for any subtopic, like a fixed embedding index."""

    def __init__(self, hits=HITS) -> None:
        self.hits = hits

    def for_subtopic(self, subtopic_id, *, top_k=5, facet=None, **_):
        return [_Hit(cid, score) for cid, score in self.hits[:top_k]]


def _job(session: Session, bank) -> LiveQuestionJobRow:
    job = LiveQuestionJobRow(
        training_session_id=bank.run.id,
        subtopic_id=bank.subtopic_ids[0],
        status=RoundStatus.RUNNING,
    )
    session.add(job)
    session.flush()
    return job


def _question(session: Session, bank, chunk_id: str) -> QuestionRow:
    question = QuestionRow(
        prompt="Q?",
        curriculum_version_id=bank.version.id,
        question_type=QuestionType.TRUE_FALSE,
        difficulty=Difficulty.EASY,
        status=QuestionStatus.APPROVED,
        live_generated=True,
        spec={"source_chunk_ids": [chunk_id]},
        content={"prompt": "Q?", "correct_answer": True, "explanation": "Yes."},
    )
    session.add(question)
    session.flush()
    return question


def _serve(session: Session, bank, chunk_id: str, ordinal: int) -> None:
    """The student was served a question grounded in ``chunk_id`` for the subtopic."""
    question = _question(session, bank, chunk_id)
    session.add(
        StudentAttemptRow(
            session_id=bank.run.id,
            student_id=bank.run.student_id,
            question_id=question.id,
            ordinal=ordinal,
            subtopic_id=bank.subtopic_ids[0],
        )
    )
    session.flush()


def _version(session: Session, bank) -> CurriculumVersionRow:
    return session.get(CurriculumVersionRow, bank.version.id)


def test_weights_decay_with_each_use_and_keep_relevance_among_fresh_chunks():
    weights = live.chunk_weights([("a", 0.9), ("b", 0.8)], {"a": 2}, decay=1.0)
    assert weights["b"] == 0.8
    assert abs(weights["a"] - 0.9 * 0.1353) < 1e-3  # exp(-2)
    assert live.chunk_weights([("a", 0.9), ("b", 0.8)], {})["a"] > 0.8


def test_a_heavily_used_chunk_is_rarely_drawn():
    weights = live.chunk_weights(HITS[:4], {"c1": 5})
    rng = random.Random(0)
    draws = Counter(rng.choices(list(weights), weights=list(weights.values()), k=10_000))
    print("\nuses={c1:5} draws over 10k:", dict(draws))
    assert draws["c1"] / 10_000 < 0.01  # was the top-1 pick every time
    assert all(draws[cid] > 2_000 for cid in ("c2", "c3", "c4"))


def test_a_students_live_questions_spread_across_the_subtopics_passages(session: Session):
    bank = _bank(session)
    retriever = FakeRetriever()
    version = _version(session, bank)

    baseline = [_chunk_for(retriever, version, bank.subtopic_ids[0]) for _ in range(8)]

    sampled = []
    for i in range(8):
        chunk_id = live._live_chunk_for(session, _job(session, bank), retriever, version)
        sampled.append(chunk_id)
        _serve(session, bank, chunk_id, ordinal=100 + i)
    print("\nbaseline top-1:", baseline, "\nLRU-weighted:  ", sampled)

    assert set(baseline) == {"c1"}
    assert set(sampled) == {"c1", "c2", "c3", "c4"}  # every passage above the floor
    assert "low" not in sampled  # below MIN_CHUNK_SCORE never grounds a question
    assert max(Counter(sampled).values()) <= 3
    assert len(set(sampled[:4])) >= 3  # fresh passages come before repeats


def test_a_finished_but_unserved_job_counts_as_a_use(session: Session):
    bank = _bank(session)
    for i, chunk_id in enumerate(["c1", "c1", "c1"]):
        _serve(session, bank, chunk_id, ordinal=100 + i)
    pending = _job(session, bank)
    pending.question_id = _question(session, bank, "c2").id
    pending.status = RoundStatus.DONE
    session.flush()

    assert live._chunk_uses(session, _job(session, bank)) == {"c1": 3, "c2": 1}


def test_uses_are_per_student_and_subtopic(session: Session):
    bank = _bank(session)
    other = _bank(session, name="Bea")
    _serve(session, other, "c1", ordinal=100)
    assert live._chunk_uses(session, _job(session, bank)) == {}


def test_the_draw_is_reproducible_for_a_job(session: Session):
    bank = _bank(session)
    _serve(session, bank, "c1", ordinal=100)
    job = _job(session, bank)
    version = _version(session, bank)
    picks = {live._live_chunk_for(session, job, FakeRetriever(), version) for _ in range(5)}
    assert len(picks) == 1


def test_without_hits_above_the_floor_it_falls_back_to_the_evidence_path(session: Session):
    bank = _bank(session)
    job = _job(session, bank)
    version = _version(session, bank)
    weak = FakeRetriever([("low", 0.1)])
    assert live._live_chunk_for(session, job, weak, version) == _chunk_for(
        None, version, bank.subtopic_ids[0]
    )
    assert live._live_chunk_for(session, job, None, version) == _chunk_for(
        None, version, bank.subtopic_ids[0]
    )

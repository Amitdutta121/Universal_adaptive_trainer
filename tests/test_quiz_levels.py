"""Levelled quizzes (ADR-093): a topic's questions are grouped into per-level slots."""

from app.domain.enums import Difficulty
from app.persistence.models import QuizQuestionRow
from app.quizzes.service import _levelled, _slots


def _q(qid: int, level: str | None) -> QuizQuestionRow:
    return QuizQuestionRow(id=qid, subtopic_id=1, position=qid, difficulty=level)


def test_slot_k_holds_the_kth_question_of_each_level():
    questions = [_q(1, "easy"), _q(2, "easy"), _q(3, "medium"), _q(4, "hard"), _q(5, "hard")]
    assert _slots(questions) == [
        {Difficulty.EASY: 1, Difficulty.MEDIUM: 3, Difficulty.HARD: 4},
        {Difficulty.EASY: 2, Difficulty.HARD: 5},
    ]


def test_every_question_is_in_exactly_one_slot():
    questions = [_q(i, ["easy", "medium", "hard"][i % 3]) for i in range(1, 11)]
    ids = [qid for slot in _slots(questions) for qid in slot.values()]
    assert sorted(ids) == list(range(1, 11))


def test_a_quiz_without_difficulties_is_not_levelled():
    assert not _levelled([_q(1, None), _q(2, None)])
    assert _levelled([_q(1, None), _q(2, "hard")])

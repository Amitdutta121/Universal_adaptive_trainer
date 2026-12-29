"""Level quiz 9 (ADR-093): label its original questions and add the hand-written gap fillers.

Before writing anything it runs every new output-prediction program (the printed output must
equal the stored answer) and every new code-completion reference against its tests, and checks
that each subtopic ends up with at least two questions per level. Idempotent: questions whose
prompt is already in the quiz are not added twice.

    .venv/Scripts/python.exe scripts/fill_quiz_difficulty.py [--dry-run]
"""

from __future__ import annotations

import contextlib
import io
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent / "data"))

from quiz9_difficulty_labels import LABELS
from quiz9_new_questions import QUESTIONS

from app.domain.enums import Difficulty, QuestionType
from app.persistence.database import get_session_factory
from app.persistence.models import QuizRow
from app.quizzes import service
from app.quizzes.schemas import QuizQuestionIn

QUIZ_ID = 9
PER_LEVEL = 2


def _run(code: str) -> tuple[str, dict]:
    out = io.StringIO()
    scope: dict = {}
    with contextlib.redirect_stdout(out):
        exec(code, scope)
    return out.getvalue().rstrip("\n"), scope


def verify() -> None:
    for i, (_sub, _level, qtype, content) in enumerate(QUESTIONS):
        if qtype == "output_prediction":
            got, _ = _run(content["code"])
            assert got == content["expected_output"], (i, got, content["expected_output"])
        elif qtype == "code_completion":
            assert "____" in content["code"] or "no blank" in content["prompt"], i
            for test in content["tests"]:
                got, scope = _run(content["reference_solution"])
                if test["assert_code"]:
                    exec(test["assert_code"], scope)
                else:
                    assert got == test["stdout"], (i, got, test["stdout"])
        elif qtype == "multiple_choice":
            assert 0 <= content["correct_option_index"] < len(content["options"]), i
    print(f"verified {len(QUESTIONS)} new questions")


def main(dry_run: bool) -> None:
    verify()
    with get_session_factory()() as session:
        quiz = session.get(QuizRow, QUIZ_ID)
        assert quiz is not None
        # Output-prediction prompts are all "What does this code print?"; compare the code too.
        codes = {(q.prompt, (q.content or {}).get("code")) for q in quiz.questions}
        new = [q for q in QUESTIONS if (q[3]["prompt"], q[3].get("code")) not in codes]

        levels = Counter()
        for q in quiz.questions:
            level = q.difficulty or LABELS.get(q.id)
            if level:
                levels[(q.subtopic_id, level)] += 1
        for sub, level, _t, _c in new:
            levels[(sub, level)] += 1
        subs = {q.subtopic_id for q in quiz.questions}
        short = [
            (s, lv.value, levels[(s, lv.value)])
            for s in sorted(subs)
            for lv in Difficulty
            if levels[(s, lv.value)] < PER_LEVEL
        ]
        assert not short, f"still short: {short}"
        print(f"{len(new)} to add; every subtopic has >= {PER_LEVEL} per level")
        if dry_run:
            return

        for q in quiz.questions:
            if q.id in LABELS and not q.difficulty:
                q.difficulty = LABELS[q.id]
        session.commit()
        if new:
            service.add_questions(
                session,
                quiz.course_id,
                QUIZ_ID,
                [
                    QuizQuestionIn(
                        subtopic_id=sub,
                        question_type=QuestionType(qtype),
                        content=content,
                        difficulty=Difficulty(level),
                    )
                    for sub, level, qtype, content in new
                ],
            )
        session.refresh(quiz)
        print("done:", Counter(q.difficulty for q in quiz.questions), len(quiz.questions))


if __name__ == "__main__":
    main(dry_run="--dry-run" in sys.argv)

"""The adaptive engine: serve the next question, fold in the score.

Responsibility
    Assemble the pure pieces (:mod:`app.adaptive.selection`,
    :mod:`app.adaptive.state`, :mod:`app.adaptive.scoring`) and the repositories
    into the adaptive loop:

    1. weakness-weighted roulette picks a subtopic;
    2. that subtopic's topic mastery picks a difficulty, one easier if the subtopic was missed;
    3. the cell's highest-priority question is served, and its priority drops;
    4. the score updates the topic's BKT state and every subtopic's weakness.

Allowed dependencies
    ``app.config``, ``app.domain``, ``app.errors``, ``app.persistence``,
    ``app.validation``. Must not import ``app.generation``,
    ``app.personalization`` or ``app.web``.
"""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adaptive.inventory import StudentBank
from app.adaptive.scoring import ScoredAnswer, chance_of_guessing, score_answer
from app.adaptive.selection import (
    Candidate,
    choose_subtopic,
    difficulty_fallback_order,
    difficulty_for,
    rank_candidates,
)
from app.adaptive.state import hold_short_of_ceiling, update_mastery, update_weakness
from app.assessment.catalog import retired_types
from app.domain.enums import CurriculumItemStatus, Difficulty, QuestionStatus
from app.domain.mastery import TOPIC_ADVANCE_CEILING, bkt_parameters_for
from app.domain.questions import LOWEST_PRIORITY, Question
from app.errors import (
    CurriculumCompletedError,
    DomainRuleError,
    FocusCompletedError,
    NoQuestionAvailableError,
)
from app.persistence.models import (
    LiveQuestionJobRow,
    QuestionRow,
    QuestionVariantRow,
    StudentAttemptRow,
    SubtopicRow,
    TrainingSessionRow,
)
from app.persistence.repositories import (
    CurriculumRepository,
    QuestionRepository,
    QuestionSetRepository,
    StudentAttemptRepository,
    StudentStateRepository,
    TrainingSessionRepository,
)

logger = logging.getLogger(__name__)

#: A question generated live for one student may be served to that student while it
#: waits for the professor. A reject (or a failed validation) withdraws it.
#: Questions in a focused run (ADR-085): one topic, then the run ends.
FOCUS_QUESTION_LIMIT = 10

LIVE_SERVABLE_STATUSES = frozenset(
    {QuestionStatus.APPROVED, QuestionStatus.VALIDATION_PASSED, QuestionStatus.GENERATED}
)


def is_servable(question: QuestionRow) -> bool:
    """Approved, or generated live and not yet withdrawn by the professor; never a retired
    type (ADR-087)."""
    if question.question_type in retired_types():
        return False
    if question.status == QuestionStatus.APPROVED:
        return True
    return bool(question.live_generated) and question.status in LIVE_SERVABLE_STATUSES


class ServedCopy:
    """A computed-figure question as one attempt shows it (ADR-080): the question row, with
    the prompt and content of the copy the attempt was given. Everything else reads through to
    the row, so a caller cannot tell it from a plain question.
    """

    def __init__(self, row: QuestionRow, variant: QuestionVariantRow) -> None:
        self._row = row
        self.variant = variant
        self.prompt = variant.prompt
        self.content = variant.content
        self.reference_solution = variant.reference_solution

    def __getattr__(self, name: str) -> object:
        return getattr(self._row, name)


def variants_of(session: Session, question_id: int) -> list[QuestionVariantRow]:
    """A computed-figure question's copies, in order; empty for any other question."""
    return list(
        session.scalars(
            select(QuestionVariantRow)
            .where(QuestionVariantRow.question_id == question_id)
            .order_by(QuestionVariantRow.ordinal)
        )
    )


def pick_variant(variants: list[QuestionVariantRow], attempt_id: int) -> QuestionVariantRow:
    """The copy an attempt gets: fixed by the attempt's id, so consecutive attempts differ."""
    return variants[attempt_id % len(variants)]


def attempt_variant(session: Session, attempt: StudentAttemptRow) -> QuestionVariantRow | None:
    """The copy ``attempt`` was served, if its question has copies."""
    if attempt.variant_id is None:
        return None
    return session.get(QuestionVariantRow, attempt.variant_id)


@dataclass(frozen=True)
class DrawPlan:
    """What :meth:`AdaptiveTrainingEngine.plan_draw` would serve, before anything is written."""

    question: QuestionRow
    ordinal: int
    subtopic_id: int
    requested: Difficulty
    served: Difficulty
    mastery: float
    fallback_used: bool
    #: The best candidate is one this student has already answered: the bank has nothing
    #: new for them in the cell the draw settled on.
    repeat: bool


@dataclass(frozen=True)
class ServedQuestion:
    """A question handed to a student, and the attempt row recording that."""

    attempt: StudentAttemptRow
    #: A :class:`ServedCopy` when the question has computed-figure copies.
    question: QuestionRow | ServedCopy
    #: True when the cell the roulette asked for was empty and the engine had to
    #: relax difficulty or redraw. Surfaced rather than hidden: a bank with gaps
    #: otherwise reads as a bank that chose these questions deliberately.
    fallback_used: bool = False
    #: Set when this is a question the session was already waiting on rather than
    #: a fresh draw.
    resumed: bool = False
    #: Generated on demand for this student rather than drawn from the bank.
    live: bool = False


@dataclass(frozen=True)
class AnsweredAttempt:
    """The result of scoring one submitted answer."""

    attempt: StudentAttemptRow
    scored: ScoredAnswer
    mastery_before: float | None
    mastery_after: float | None


class AdaptiveTrainingEngine:
    """Selects the next question for a student and folds in the resulting score."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._runs = TrainingSessionRepository(session)
        self._attempts = StudentAttemptRepository(session)
        self._state = StudentStateRepository(session)
        self._sets = QuestionSetRepository(session)
        self._bank = StudentBank(session)
        self._questions = QuestionRepository(session)
        self._curriculum = CurriculumRepository(session)

    # ---------------------------------------------------------------- serving

    def serve_next(self, training_session_id: int) -> ServedQuestion:
        """Draw and serve the next question for a training session.

        Idempotent while a question is outstanding: asking again returns the
        question already served rather than drawing a new one. Otherwise
        reloading the page would abandon the open attempt and let a student skip
        anything they disliked -- a selection bias the mastery estimate cannot
        see.

        Raises:
            NotFoundError: if the session does not exist.
            DomainRuleError: if the session has ended, or lost its question set.
            NoQuestionAvailableError: if no subtopic in the set can be served.
        """
        run = self.open_run(training_session_id)
        resumed = self.resume(run)
        if resumed is not None:
            return resumed
        self.end_if_limit_reached(run)
        return self.serve_plan(run, self.plan_draw(run))

    def end_if_limit_reached(self, run: TrainingSessionRow) -> None:
        """End a focused run that has served its question limit (ADR-085).

        Checked only when a new question would be drawn, so the last one is still answered.

        Raises:
            FocusCompletedError: the run reached its limit and has been ended.
        """
        if not self.limit_reached(run):
            return
        self._runs.end(run)
        raise FocusCompletedError(
            "You have finished this practice.",
            detail=f"Session {run.id} served its {run.question_limit} questions and has ended.",
        )

    def limit_reached(self, run: TrainingSessionRow) -> bool:
        """Whether a focused run has served its question limit (ADR-085). Writes nothing."""
        if run.question_limit is None:
            return False
        return self._attempts.next_ordinal(run.id) - 1 >= run.question_limit

    def open_run(self, training_session_id: int) -> TrainingSessionRow:
        """The session, refused if it has ended or lost its question set."""
        run = self._runs.get(training_session_id)
        if run.ended_at is not None:
            raise DomainRuleError(
                "This training session has ended.",
                detail=f"Session {run.id} ended at {run.ended_at.isoformat()}.",
            )
        if run.set_version_id is None:
            raise DomainRuleError(
                "This training session's question set no longer exists.",
                detail=(
                    f"Session {run.id} was pinned to a set that has been deleted. "
                    "Start a new session against a current set."
                ),
            )
        return run

    def resume(self, run: TrainingSessionRow) -> ServedQuestion | None:
        """The question this session is already waiting on, if any."""
        open_attempt = self._attempts.open_attempt(run.id)
        if open_attempt is None:
            return None
        question = self._questions.get(open_attempt.question_id)
        if not is_servable(question):
            raise NoQuestionAvailableError("The outstanding question is no longer approved.")
        live = self._session.scalar(
            select(LiveQuestionJobRow.id).where(LiveQuestionJobRow.attempt_id == open_attempt.id)
        )
        variant = attempt_variant(self._session, open_attempt)
        return ServedQuestion(
            attempt=open_attempt,
            question=question if variant is None else ServedCopy(question, variant),
            resumed=True,
            live=live is not None,
        )

    def plan_draw(self, run: TrainingSessionRow) -> DrawPlan:
        """Roulette, difficulty, candidate -- with the ADR-041 fallbacks. Writes nothing.

        Except that a student past every topic has their session ended, as when serving.
        """
        set_version_id = run.set_version_id
        assert set_version_id is not None  # checked by the caller

        servable = self._bank.servable_subtopic_ids(set_version_id)
        if not servable:
            raise NoQuestionAvailableError(
                "This question set has no approved questions to serve.",
                detail=(
                    f"Set {set_version_id} holds no approved question tagged with any subtopic. "
                    "Approve questions, then freeze a new set."
                ),
            )

        curriculum_version_id = self._sets.get(set_version_id).curriculum_version_id
        if run.focus_topic_id is not None:
            # A focused run draws from its one topic's subtopics only, still weighted by
            # weakness below; the curriculum walk is skipped.
            pool = servable & self._topic_subtopic_ids(run.focus_topic_id)
            if not pool:
                raise NoQuestionAvailableError(
                    "This topic has no question to serve yet.",
                    detail=f"Set {set_version_id} holds no approved question for this topic.",
                )
        elif curriculum_version_id is None:
            # The curriculum this set was frozen against was later deleted.
            # There is nothing left to sequence against, so fall back to
            # pooling every servable subtopic as before.
            pool = servable
        else:
            pool = self._current_topic_pool(run, curriculum_version_id, servable)
            if pool is None:
                self._runs.end(run)
                raise CurriculumCompletedError(
                    "This student has completed every topic in this curriculum.",
                    detail=(
                        f"Session {run.id} reached the end of curriculum "
                        f"{curriculum_version_id}; the session has been ended."
                    ),
                )

        ordinal = self._attempts.next_ordinal(run.id)
        # Seeded from the session and the position, so a run replays exactly
        # without any generator state being carried between requests.
        rng = random.Random(f"{run.rng_seed}:{ordinal}")

        weights = self._state.weaknesses_for(run.student_id, pool)
        topic_of = self._curriculum.topic_ids_for(pool)
        answered = self._attempts.answered_question_ids(run.student_id)

        fallback_used = False
        while weights:
            subtopic_id = choose_subtopic(weights, rng)
            topic_id = topic_of.get(subtopic_id)
            if topic_id is None:
                # The subtopic was deleted between the two queries above.
                weights.pop(subtopic_id)
                continue

            mastery = self._state.mastery_for(run.student_id, topic_id)
            requested = difficulty_for(mastery, weights[subtopic_id])

            picked = self._pick_in_subtopic(
                set_version_id, subtopic_id=subtopic_id, requested=requested, answered=answered
            )
            if picked is None:
                logger.info(
                    "Session %s: subtopic %s has no question at any difficulty; redrawing.",
                    run.id,
                    subtopic_id,
                )
                weights.pop(subtopic_id)
                fallback_used = True
                continue

            question, served_difficulty = picked
            if served_difficulty is not requested:
                logger.info(
                    "Session %s: subtopic %s had no %s question; serving %s instead.",
                    run.id,
                    subtopic_id,
                    requested.value,
                    served_difficulty.value,
                )
                fallback_used = True

            return DrawPlan(
                question=question,
                ordinal=ordinal,
                subtopic_id=subtopic_id,
                requested=requested,
                served=served_difficulty,
                mastery=mastery,
                fallback_used=fallback_used,
                repeat=question.id in answered,
            )

        raise NoQuestionAvailableError(
            "No question in this set could be served.",
            detail=(
                f"Every subtopic in set {set_version_id} was exhausted at every difficulty. "
                "The coverage page names the gaps."
            ),
        )

    def _topic_subtopic_ids(self, topic_id: int) -> set[int]:
        """The subtopics of one topic, deleted ones excluded."""
        return set(
            self._session.scalars(
                select(SubtopicRow.id).where(
                    SubtopicRow.topic_id == topic_id,
                    SubtopicRow.review_status != CurriculumItemStatus.DELETED,
                )
            )
        )

    def _current_topic_pool(
        self, run: TrainingSessionRow, curriculum_version_id: int, servable: set[int]
    ) -> set[int] | None:
        """The subtopics of whichever topic this student is currently on.

        Walks the curriculum in position order. A topic already past
        ``TOPIC_ADVANCE_CEILING`` is skipped: the student has moved past it.
        A topic with nothing servable under it is also skipped so a bank gap
        early in the curriculum cannot stall a student who is otherwise ready
        to advance -- but if that gap is what stops the walk from finding
        anything to serve, it is reported as the bank problem it is rather
        than read as the student having finished. ``None`` means every topic
        was past the ceiling with no gap in between: the curriculum is
        genuinely done.

        Raises:
            NoQuestionAvailableError: if the walk ends without a servable
                topic and at least one topic along the way was skipped for
                having nothing servable rather than for being mastered.
        """
        saw_gap = False
        for topic_id, subtopic_ids in self._curriculum.topics_with_subtopics_in_order(
            curriculum_version_id
        ):
            mastery = self._state.mastery_for(run.student_id, topic_id)
            if mastery >= TOPIC_ADVANCE_CEILING:
                continue
            pool = servable.intersection(subtopic_ids)
            if not pool:
                saw_gap = True
                continue
            return pool
        if saw_gap:
            raise NoQuestionAvailableError(
                "No topic at this student's current position has a servable question.",
                detail=(
                    f"Curriculum {curriculum_version_id} has a gap at or after this student's "
                    "current topic. Approve questions for it, then freeze a new set."
                ),
            )
        return None

    def _pick_in_subtopic(
        self,
        set_version_id: int,
        *,
        subtopic_id: int,
        requested: Difficulty,
        answered: set[int],
    ) -> tuple[QuestionRow, Difficulty] | None:
        """Best question for this subtopic, relaxing difficulty if the cell is empty."""
        for difficulty in difficulty_fallback_order(requested):
            rows = self._bank.candidates_for_cell(
                set_version_id, subtopic_id=subtopic_id, difficulty=difficulty
            )
            if not rows:
                continue
            ranked = rank_candidates(
                [
                    Candidate(
                        question_id=question_id,
                        priority=priority,
                        times_used=times_used,
                        answered_by_student=question_id in answered,
                    )
                    for question_id, priority, times_used in rows
                ]
            )
            return self._questions.get(ranked[0].question_id), difficulty
        return None

    def serve_plan(self, run: TrainingSessionRow, plan: DrawPlan) -> ServedQuestion:
        return self._serve(
            run,
            question=plan.question,
            ordinal=plan.ordinal,
            subtopic_id=plan.subtopic_id,
            requested=plan.requested,
            served=plan.served,
            mastery=plan.mastery,
            fallback_used=plan.fallback_used,
        )

    def serve_live(
        self,
        run: TrainingSessionRow,
        question: QuestionRow,
        *,
        subtopic_id: int | None,
        requested: Difficulty,
        mastery: float,
    ) -> ServedQuestion:
        """Serve a question generated on demand for this session.

        Raises:
            NoQuestionAvailableError: the professor withdrew it before it was served.
        """
        if not is_servable(question):
            raise NoQuestionAvailableError("The question generated for you was withdrawn.")
        served = Difficulty(question.difficulty)
        return self._serve(
            run,
            question=question,
            ordinal=self._attempts.next_ordinal(run.id),
            subtopic_id=subtopic_id,
            requested=requested,
            served=served,
            mastery=mastery,
            fallback_used=served is not requested,
            live=True,
        )

    def live_target(
        self, run: TrainingSessionRow, candidates: set[int]
    ) -> tuple[int, Difficulty, float] | None:
        """The (subtopic, difficulty, mastery) to generate for when the bank has nothing.

        The same choice a draw makes -- the student's current topic, a weakness-weighted
        subtopic in it, the difficulty its mastery calls for -- over the subtopics the
        caller can generate for rather than the ones the bank can serve. ``None`` when no
        topic short of the advance ceiling has one.
        """
        set_version_id = run.set_version_id
        assert set_version_id is not None
        if run.focus_topic_id is not None:
            pool = candidates & self._topic_subtopic_ids(run.focus_topic_id)
            if not pool:
                return None
            ordinal = self._attempts.next_ordinal(run.id)
            rng = random.Random(f"{run.rng_seed}:{ordinal}")
            weights = self._state.weaknesses_for(run.student_id, pool)
            subtopic_id = choose_subtopic(weights, rng)
            mastery = self._state.mastery_for(run.student_id, run.focus_topic_id)
            return subtopic_id, difficulty_for(mastery, weights[subtopic_id]), mastery
        curriculum_version_id = self._sets.get(set_version_id).curriculum_version_id
        if curriculum_version_id is None:
            return None
        for topic_id, subtopic_ids in self._curriculum.topics_with_subtopics_in_order(
            curriculum_version_id
        ):
            mastery = self._state.mastery_for(run.student_id, topic_id)
            if mastery >= TOPIC_ADVANCE_CEILING:
                continue
            pool = candidates.intersection(subtopic_ids)
            if not pool:
                continue
            ordinal = self._attempts.next_ordinal(run.id)
            rng = random.Random(f"{run.rng_seed}:{ordinal}")
            weights = self._state.weaknesses_for(run.student_id, pool)
            subtopic_id = choose_subtopic(weights, rng)
            return subtopic_id, difficulty_for(mastery, weights[subtopic_id]), mastery
        return None

    def _serve(
        self,
        run: TrainingSessionRow,
        *,
        question: QuestionRow,
        ordinal: int,
        subtopic_id: int | None,
        requested: Difficulty,
        served: Difficulty,
        mastery: float,
        fallback_used: bool,
        live: bool = False,
    ) -> ServedQuestion:
        """Record the serve: drop the question's priority, open an attempt."""
        # The fixed rule: a served question sinks to the back of the bank so
        # another is preferred next time. Global to the bank, by design.
        question.priority = LOWEST_PRIORITY
        question.times_used = (question.times_used or 0) + 1

        attempt = self._attempts.add(
            StudentAttemptRow(
                session_id=run.id,
                student_id=run.student_id,
                question_id=question.id,
                ordinal=ordinal,
                subtopic_id=subtopic_id,
                requested_difficulty=requested,
                served_difficulty=served,
                mastery_before=mastery,
            )
        )
        # A computed-figure question: this attempt gets one copy, and is scored against it.
        variants = variants_of(self._session, question.id)
        variant = pick_variant(variants, attempt.id) if variants else None
        if variant is not None:
            attempt.variant_id = variant.id
            self._session.flush()
        logger.info(
            "Session %s served question %s (subtopic %s, %s) as attempt %s.",
            run.id,
            question.id,
            subtopic_id,
            served.value,
            attempt.ordinal,
        )
        return ServedQuestion(
            attempt=attempt,
            question=question if variant is None else ServedCopy(question, variant),
            fallback_used=fallback_used,
            resumed=False,
            live=live,
        )

    # ---------------------------------------------------------------- scoring

    def submit_answer(self, attempt_id: int, answer: str) -> AnsweredAttempt:
        """Score an answer, then update the student's mastery and weaknesses.

        Raises:
            NotFoundError: if the attempt does not exist.
            DomainRuleError: if it was already answered, or cannot be marked.
        """
        attempt = self._attempts.get(attempt_id)
        if attempt.score is not None:
            raise DomainRuleError(
                "This question has already been answered.",
                detail=f"Attempt {attempt.id} was scored at {attempt.answered_at}.",
            )

        row = self._questions.get(attempt.question_id)
        question = Question.model_validate(row)
        variant = attempt_variant(self._session, attempt)
        if variant is not None:
            # Scored against the key of the copy this attempt was shown.
            question = question.model_copy(
                update={
                    "prompt": variant.prompt,
                    "content": variant.content,
                    "reference_solution": variant.reference_solution,
                }
            )
        scored = score_answer(question, answer)

        mastery_before, mastery_after = self._update_mastery(
            student_id=attempt.student_id,
            topic_id=row.topic_id,
            score=scored.score,
            difficulty=row.difficulty,
            chance=chance_of_guessing(question),
        )
        self._update_weaknesses(
            student_id=attempt.student_id,
            subtopic_ids=list(row.subtopic_ids),
            score=scored.score,
        )

        attempt.answer = answer
        attempt.score = scored.score
        attempt.passed_tests = scored.passed_tests
        attempt.total_tests = scored.total_tests
        attempt.mastery_after = mastery_after
        attempt.answered_at = datetime.now(UTC)
        self._session.flush()

        logger.info(
            "Attempt %s scored %.1f; topic %s mastery %s -> %s.",
            attempt.id,
            scored.score,
            row.topic_id,
            mastery_before,
            mastery_after,
        )
        return AnsweredAttempt(
            attempt=attempt,
            scored=scored,
            mastery_before=mastery_before,
            mastery_after=mastery_after,
        )

    def _update_mastery(
        self,
        *,
        student_id: int,
        topic_id: int | None,
        score: float,
        difficulty: Difficulty | str | None,
        chance: float | None,
    ) -> tuple[float | None, float | None]:
        """Fold one score into the question's topic, weighed by its difficulty (ADR-098).
        No topic, no update."""
        if topic_id is None:
            # A question that outlived its topic. The weakness update below still
            # applies, so the answer is not wasted.
            logger.warning("Scored an answer for a question with no topic; mastery unchanged.")
            return None, None
        before = self._state.mastery_for(student_id, topic_id)
        after = hold_short_of_ceiling(
            before, update_mastery(before, score, bkt_parameters_for(difficulty, chance))
        )
        self._state.record_mastery(student_id, topic_id, after)
        return before, after

    def _update_weaknesses(self, *, student_id: int, subtopic_ids: list[int], score: float) -> None:
        """Fold one score into *every* subtopic the question exercised.

        All of them, not just the one the roulette drew: the question assessed
        each subtopic it was tagged with, so each has been measured.
        """
        if not subtopic_ids:
            return
        current = self._state.weaknesses_for(student_id, subtopic_ids)
        for subtopic_id in subtopic_ids:
            self._state.record_weakness(
                student_id, subtopic_id, update_weakness(current[subtopic_id], score)
            )


__all__ = [
    "AdaptiveTrainingEngine",
    "AnsweredAttempt",
    "DrawPlan",
    "ServedQuestion",
    "is_servable",
]

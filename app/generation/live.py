"""Live questions: generate one on demand when a student has nothing new to answer.

A student on a live classroom link asks for their next question. When the bank has nothing
to serve, or only a question this student has already answered, :func:`next_for_session`
plans one target for the cell the adaptive engine wanted and records a ``QUEUED``
:class:`LiveQuestionJobRow` instead of serving. :func:`run_live_job` then runs in the
background with the setup's aligned generator -- the same path as a setup round: an approved
style drawn by the professor's rejects, examples and "already in the bank" questions
(ADR-063 point 3), the answer check, the difficulty and topic judges and the custom rules, retried
with the failure reason and dropped if it still fails. The client polls ``/next``; once the
job is ``DONE`` that question is served to this student. An answer starts that job at once
(:func:`prefetch_next`), so it is written while the student reads their result.

A live question passes every judge but has not necessarily been seen by the professor. It is
routed like any round question (auto-approved when the judges are trusted, otherwise left in
the review queue) and is servable to the student it was made for while it waits. Anyone
else gets it only once approved; a reject withdraws it.

Only managed classroom sets (:func:`app.adaptive.inventory.is_live_set`) with a question
setup generate: an ordinary frozen snapshot never gains questions.
"""

from __future__ import annotations

import logging
import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.adaptive import AdaptiveTrainingEngine, ServedQuestion
from app.adaptive.inventory import is_live_set
from app.adaptive.selection import difficulty_fallback_order
from app.adaptive.service import DrawPlan
from app.config import get_settings
from app.domain.enums import Difficulty, RoundStatus
from app.errors import (
    AdaptiveTrainerError,
    InvalidQuestionSpecError,
    NoQuestionAvailableError,
)
from app.evaluation import new_run_id
from app.evaluation.custom import CustomRule
from app.generation.rounds import (
    MIN_CHUNK_SCORE,
    _cell_styles,
    _chunk_for,
    _lesson_supported,
    accepted_examples,
    course_type_weights,
    default_embedder,
    mix_weights,
    style_rejects,
    style_weights,
)
from app.generation.spec import build_question_spec, require_approved_version
from app.llm import StructuredLLMClient
from app.persistence.models import (
    CurriculumVersionRow,
    LiveQuestionJobRow,
    QuestionRow,
    QuestionSetupRow,
    StudentAttemptRow,
    TrainingSessionRow,
)
from app.persistence.repositories import (
    CustomJudgeRepository,
    LiveQuestionJobRepository,
    QuestionSetRepository,
    QuestionSetupRepository,
    source_chunk_ids,
)
from app.retrieval.chunks import ChunkEmbeddingStore, ChunkRetriever
from app.retrieval.duplicates import DuplicateChecker
from app.retrieval.embedder import Embedder
from app.styles import styles_for
from app.subjects import profile_for_version

logger = logging.getLogger(__name__)

#: A job still queued or running after this long is taken to have died with its worker.
LIVE_JOB_TIMEOUT = timedelta(minutes=10)
#: After a failed job, ``/next`` falls back to the bank for this long rather than paying for
#: another attempt on every poll. The student can still ask for one explicitly.
LIVE_RETRY_COOLDOWN = timedelta(minutes=5)
#: How many retrieval hits for the subtopic a live question may be grounded in.
LIVE_CHUNK_TOP_K = 5
#: Live questions skip the AI judges (ADR-100): the answer check and the duplicate check
#: still run, and a question too close to an existing one is retried with those questions.
LIVE_JUDGES = False
#: Each earlier use of a chunk for this student and subtopic multiplies its weight by
#: ``exp(-LIVE_CHUNK_REUSE_DECAY)`` (1.0 -> x0.37 per use), so repeats fade without vanishing.
LIVE_CHUNK_REUSE_DECAY = 1.0
#: The window the daily caps count over.
CAP_WINDOW = timedelta(hours=24)


@dataclass(frozen=True)
class LiveTarget:
    setup_id: int
    subtopic_id: int
    requested: Difficulty
    difficulty: Difficulty
    style_id: str
    mastery: float


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _llm_ready() -> bool:
    from app.settings_store import ModelRole, settings_for

    return settings_for(ModelRole.GENERATION).llm_configured


# ------------------------------------------------------------------ planning


def plan_target(
    session: Session,
    engine: AdaptiveTrainingEngine,
    run: TrainingSessionRow,
    plan: DrawPlan | None,
    *,
    rng: random.Random | None = None,
) -> LiveTarget | None:
    """The cell to generate for, with an approved style, or ``None`` when live is off.

    With a draw that only found a repeat, the drawn subtopic at the requested difficulty;
    with no draw at all, the engine's choice over the subtopics that have approved styles.
    The difficulty relaxes the way a draw does when no approved style can be written at it.
    """
    if run.set_version_id is None:
        return None
    bank = QuestionSetRepository(session).get(run.set_version_id)
    if not is_live_set(bank) or bank.curriculum_version_id is None:
        return None
    setup = QuestionSetupRepository(session).current(bank.curriculum_version_id)
    if setup is None:
        return None
    profile = profile_for_version(session, bank.curriculum_version_id)
    library = {style.id: style for style in styles_for(session, profile)}
    # Read per draw (ADR-101): a changed mix steers the next question, never earlier ones.
    type_weights = course_type_weights(session, profile.course_id)

    if plan is not None:
        subtopic_id, requested, mastery = plan.subtopic_id, plan.requested, plan.mastery
    else:
        candidates = {
            int(subtopic_id)
            for subtopic_id, styles in (setup.approved_styles or {}).items()
            if any(style_id in library for style_id in styles)
        }
        chosen = engine.live_target(run, candidates)
        if chosen is None:
            return None
        subtopic_id, requested, mastery = chosen

    rejects = style_rejects(session, bank.curriculum_version_id)
    for difficulty in difficulty_fallback_order(requested):
        cell = (subtopic_id, difficulty)
        styles = _cell_styles(setup, library, cell)
        weights = mix_weights(
            style_weights(styles, {s: rejects.get((cell, s), 0) for s in styles}),
            library,
            type_weights,
        )
        pool = [s for s in styles if weights.get(s, 0) > 0]
        if pool:
            style_id = (rng or random.Random()).choices(pool, weights=[weights[s] for s in pool])[0]
            return LiveTarget(setup.id, subtopic_id, requested, difficulty, style_id, mastery)
    return None


def _lock_run(session: Session, training_session_id: int) -> None:
    """Serialize job creation for one session (a second tab, an overlapping poll)."""
    if session.get_bind().dialect.name == "sqlite":
        session.execute(
            update(TrainingSessionRow)
            .where(TrainingSessionRow.id == training_session_id)
            .values(id=TrainingSessionRow.id)
        )
    else:
        session.execute(
            select(TrainingSessionRow.id)
            .where(TrainingSessionRow.id == training_session_id)
            .with_for_update()
        )


def _expire_stale(session: Session, job: LiveQuestionJobRow) -> bool:
    """Fail a job whose worker evidently died; ``True`` when it did."""
    started = job.started_at or job.created_at
    if datetime.now(UTC) - _aware(started) < LIVE_JOB_TIMEOUT:
        return False
    job.status = RoundStatus.FAILED
    job.error = "Generating the question took too long."
    job.finished_at = datetime.now(UTC)
    session.flush()
    return True


def _in_cooldown(job: LiveQuestionJobRow | None) -> bool:
    if job is None or RoundStatus(job.status) is not RoundStatus.FAILED:
        return False
    finished = job.finished_at or job.created_at
    return datetime.now(UTC) - _aware(finished) < LIVE_RETRY_COOLDOWN


def next_for_session(
    session: Session, training_session_id: int, *, force: bool = False
) -> ServedQuestion | LiveQuestionJobRow:
    """Serve the next question, or the live job generating one. Flushes, does not commit.

    In order: the question already outstanding; a finished live question not yet served; a
    live job still running; a fresh bank draw unless it is empty or a repeat; else a new live
    job for the cell the draw wanted. When live generation is unavailable (not a classroom
    set, no setup, no approved style for the cell, no LLM, or a failure moments ago) the bank
    behaves as before: the repeat is served, or nothing is.

    ``force`` asks for a live question even right after a failure: the student pressed retry.

    Raises:
        NotFoundError, DomainRuleError, CurriculumCompletedError: as the engine does.
        NoQuestionAvailableError: nothing to serve and nothing to generate.
    """
    engine = AdaptiveTrainingEngine(session)
    jobs = LiveQuestionJobRepository(session)
    run = engine.open_run(training_session_id)
    resumed = engine.resume(run)
    if resumed is not None:
        return resumed
    engine.end_if_limit_reached(run)

    ready = jobs.ready(run.id)
    if ready is not None:
        served = _serve_ready(session, engine, run, ready)
        if served is not None:
            return served

    active = jobs.active(run.id)
    if active is not None and not _expire_stale(session, active):
        return active

    try:
        plan: DrawPlan | None = engine.plan_draw(run)
        empty: NoQuestionAvailableError | None = None
    except NoQuestionAvailableError as exc:
        plan, empty = None, exc
    if plan is not None and not plan.repeat:
        return engine.serve_plan(run, plan)

    latest = jobs.latest(run.id)
    started = _start_job(session, engine, run, plan, force=force)
    if started is not None:
        return started

    if plan is not None:
        return engine.serve_plan(run, plan)
    assert empty is not None
    if latest is not None and latest.error and _in_cooldown(latest):
        raise NoQuestionAvailableError(
            "We couldn't make a new question for you just now.",
            detail=latest.error,
        )
    raise empty


def _start_job(
    session: Session,
    engine: AdaptiveTrainingEngine,
    run: TrainingSessionRow,
    plan: DrawPlan | None,
    *,
    force: bool,
) -> LiveQuestionJobRow | None:
    """The live job for the cell ``plan`` wanted, or ``None`` when live generation is off.

    Returns the run's active job instead when one appeared meanwhile (a second tab, or the
    job :func:`prepare_next` started after the last answer).
    """
    jobs = LiveQuestionJobRepository(session)
    if (not force and _in_cooldown(jobs.latest(run.id))) or not _llm_ready():
        return None
    target = plan_target(session, engine, run, plan)
    if target is None:
        return None
    _lock_run(session, run.id)
    existing = jobs.active(run.id)
    if existing is not None:
        return existing
    if _daily_cap_reached(session, run, target.setup_id):
        return None
    return _create_job(session, run, target)


def _daily_cap_reached(session: Session, run: TrainingSessionRow, setup_id: int) -> bool:
    """Whether this student or this course has had its live questions for the day (ADR-106)."""
    settings = get_settings()
    recent = (
        select(func.count())
        .select_from(LiveQuestionJobRow)
        .where(LiveQuestionJobRow.created_at >= datetime.now(UTC) - CAP_WINDOW)
    )
    by_student = session.scalar(
        recent.join(
            TrainingSessionRow, LiveQuestionJobRow.training_session_id == TrainingSessionRow.id
        ).where(TrainingSessionRow.student_id == run.student_id)
    )
    if (by_student or 0) >= settings.questions_live_daily_cap_per_student:
        logger.warning("Session %s: student's daily live question cap reached.", run.id)
        return True
    course_id = (
        select(CurriculumVersionRow.course_id)
        .join(QuestionSetupRow, QuestionSetupRow.curriculum_version_id == CurriculumVersionRow.id)
        .where(QuestionSetupRow.id == setup_id)
        .scalar_subquery()
    )
    by_course = session.scalar(
        recent.join(QuestionSetupRow, LiveQuestionJobRow.setup_id == QuestionSetupRow.id)
        .join(
            CurriculumVersionRow, QuestionSetupRow.curriculum_version_id == CurriculumVersionRow.id
        )
        .where(CurriculumVersionRow.course_id.is_not_distinct_from(course_id))
    )
    if (by_course or 0) >= settings.questions_live_daily_cap_per_course:
        logger.warning("Session %s: course's daily live question cap reached.", run.id)
        return True
    return False


def prepare_next(session: Session, training_session_id: int) -> LiveQuestionJobRow | None:
    """Start, right after an answer, the live job the student's next ``/next`` would start.

    So the question is being written while the student reads their result, not after they
    press "Next question". Mastery already includes the answer, so the cell is the one
    ``/next`` would draw. Starts nothing (``None``) when ``/next`` would not generate: a
    question still open, the focused run at its limit, a job already ready or running, or
    an unseen bank question to serve. Flushes, does not commit; the caller rolls back on
    ``None`` or an error, which also undoes a session :meth:`plan_draw` ended.

    Raises:
        AdaptiveTrainerError: as :meth:`AdaptiveTrainingEngine.plan_draw` does.
    """
    engine = AdaptiveTrainingEngine(session)
    jobs = LiveQuestionJobRepository(session)
    run = engine.open_run(training_session_id)
    if engine.resume(run) is not None or engine.limit_reached(run):
        return None
    if jobs.ready(run.id) is not None:
        return None
    active = jobs.active(run.id)
    if active is not None and not _expire_stale(session, active):
        return None
    try:
        plan: DrawPlan | None = engine.plan_draw(run)
    except NoQuestionAvailableError:
        plan = None
    if plan is not None and not plan.repeat:
        return None
    return _start_job(session, engine, run, plan, force=False)


def prefetch_next(
    training_session_id: int, *, session_factory: Callable[[], Session] | None = None
) -> None:
    """Background body after an answer: :func:`prepare_next`, then run the job it started.

    Opens its own session. Never raises out of the task: a failure here only means the
    student waits for ``/next`` to start the job, as before.
    """
    if session_factory is None:
        from app.persistence.database import get_session_factory

        session_factory = get_session_factory()
    session = session_factory()
    job_id: int | None = None
    try:
        job = prepare_next(session, training_session_id)
        if job is None:
            session.rollback()
        else:
            session.commit()
            job_id = job.id
    except AdaptiveTrainerError as exc:
        session.rollback()
        logger.info("Session %s: no prefetch (%s).", training_session_id, exc.message)
    except Exception:
        session.rollback()
        logger.exception("Session %s: prefetch failed", training_session_id)
    finally:
        session.close()
    if job_id is not None:
        logger.info("Session %s: prefetching live job %s.", training_session_id, job_id)
        run_live_job(job_id, session_factory=session_factory)


def _serve_ready(
    session: Session,
    engine: AdaptiveTrainingEngine,
    run: TrainingSessionRow,
    job: LiveQuestionJobRow,
) -> ServedQuestion | None:
    question = session.get(QuestionRow, job.question_id)
    if question is None:
        job.status = RoundStatus.FAILED
        job.error = "The generated question was deleted before it was served."
        session.flush()
        return None
    try:
        served = engine.serve_live(
            run,
            question,
            subtopic_id=job.subtopic_id,
            requested=Difficulty(job.requested_difficulty),
            mastery=job.mastery,
        )
    except NoQuestionAvailableError:
        job.status = RoundStatus.FAILED
        job.error = "The professor withdrew the generated question before it was served."
        session.flush()
        return None
    job.attempt_id = served.attempt.id
    session.flush()
    return served


def _create_job(
    session: Session, run: TrainingSessionRow, target: LiveTarget
) -> LiveQuestionJobRow:
    job = LiveQuestionJobRepository(session).add(
        LiveQuestionJobRow(
            training_session_id=run.id,
            setup_id=target.setup_id,
            subtopic_id=target.subtopic_id,
            requested_difficulty=target.requested,
            difficulty=target.difficulty,
            style_id=target.style_id,
            mastery=target.mastery,
            status=RoundStatus.QUEUED,
        )
    )
    logger.info(
        "Session %s: live job %s for subtopic %s at %s (%s).",
        run.id,
        job.id,
        target.subtopic_id,
        target.difficulty.value,
        target.style_id,
    )
    return job


# ------------------------------------------------------------------ chunk choice


def chunk_weights(
    hits: list[tuple[str, float]],
    uses: dict[str, int],
    *,
    decay: float = LIVE_CHUNK_REUSE_DECAY,
) -> dict[str, float]:
    """Sampling weight per candidate chunk: ``score * exp(-decay * uses)``.

    Relevance still dominates among fresh chunks; every earlier use for this student and
    subtopic shrinks a chunk's weight, so the next question tends to a passage not yet seen.
    """
    return {chunk_id: score * math.exp(-decay * uses.get(chunk_id, 0)) for chunk_id, score in hits}


def _chunk_uses(session: Session, job: LiveQuestionJobRow) -> dict[str, int]:
    """How often each chunk already grounded a question for this student and subtopic.

    Counts every serve of a question drawn for the subtopic (bank or live), plus questions
    this session's other live jobs finished but have not served yet, so a prefetch does not
    repeat the passage of the question still waiting.
    """
    run = session.get(TrainingSessionRow, job.training_session_id)
    if run is None or job.subtopic_id is None:
        return {}
    question_ids = list(
        session.scalars(
            select(StudentAttemptRow.question_id).where(
                StudentAttemptRow.student_id == run.student_id,
                StudentAttemptRow.subtopic_id == job.subtopic_id,
            )
        )
    )
    question_ids += [
        qid
        for qid in session.scalars(
            select(LiveQuestionJobRow.question_id).where(
                LiveQuestionJobRow.training_session_id == job.training_session_id,
                LiveQuestionJobRow.subtopic_id == job.subtopic_id,
                LiveQuestionJobRow.id != job.id,
                LiveQuestionJobRow.question_id.is_not(None),
                LiveQuestionJobRow.attempt_id.is_(None),
            )
        )
        if qid is not None
    ]
    if not question_ids:
        return {}
    chunks_of = {
        row.id: source_chunk_ids(row)
        for row in session.scalars(select(QuestionRow).where(QuestionRow.id.in_(question_ids)))
    }
    uses: dict[str, int] = {}
    for qid in question_ids:
        for chunk_id in chunks_of.get(qid, []):
            uses[chunk_id] = uses.get(chunk_id, 0) + 1
    return uses


def _live_chunk_for(
    session: Session,
    job: LiveQuestionJobRow,
    retriever: ChunkRetriever | None,
    version: CurriculumVersionRow,
) -> str | None:
    """The chunk to ground a live question in: a weighted draw over the subtopic's top
    retrieval hits that favours passages this student has not been asked about yet
    (least-recently-used), else the subtopic's evidence like a round target.

    The draw is reproducible: ``Random(f"{run.rng_seed}:chunk:{job.id}")``.
    """
    if job.subtopic_id is None:
        return None
    hits: list[tuple[str, float]] = []
    if retriever is not None:
        try:
            found = retriever.for_subtopic(job.subtopic_id, top_k=LIVE_CHUNK_TOP_K)
        except AdaptiveTrainerError as exc:
            logger.warning("live job %s: retrieval failed: %s", job.id, exc)
            found = []
        hits = [(hit.chunk_id, hit.score) for hit in found if hit.score >= MIN_CHUNK_SCORE]
    if not hits:
        return _chunk_for(None, version, job.subtopic_id)
    uses = _chunk_uses(session, job)
    weights = chunk_weights(hits, uses)
    run = session.get(TrainingSessionRow, job.training_session_id)
    rng = random.Random(f"{run.rng_seed if run else 0}:chunk:{job.id}")
    chunk_id = rng.choices(list(weights), weights=list(weights.values()))[0]
    logger.info(
        "live job %s: chunk %s from %s (uses %s)",
        job.id,
        chunk_id,
        {cid: round(w, 4) for cid, w in weights.items()},
        uses,
    )
    return chunk_id


# ------------------------------------------------------------------ running


def _generate(
    session: Session,
    job: LiveQuestionJobRow,
    *,
    client: StructuredLLMClient | None,
    embedder: Embedder | None,
) -> QuestionRow | str:
    """One question for the job, or the reason there is none in the student's terms."""
    from app.generation.service import GenerationService

    setup = QuestionSetupRepository(session).get(job.setup_id) if job.setup_id else None
    if setup is None or job.subtopic_id is None:
        return "This classroom is no longer set up for new questions."
    version = require_approved_version(session, setup.curriculum_version_id)
    library = {
        style.id: style for style in styles_for(session, profile_for_version(session, version.id))
    }
    style = library.get(str(job.style_id))
    if style is None:
        return "The question style chosen for you is no longer available."
    retriever = (
        ChunkRetriever(session, ChunkEmbeddingStore(session, embedder))
        if embedder is not None
        else None
    )
    chunk_id = _live_chunk_for(session, job, retriever, version)
    if chunk_id is None:
        return "No part of the book teaches this subtopic yet."

    difficulty = Difficulty(job.difficulty)
    if LIVE_JUDGES and difficulty is Difficulty.HARD:
        supported, reason = _lesson_supported(
            session,
            client,
            version_id=version.id,
            question_type=style.question_type.value,
            chunk_id=chunk_id,
        )
        if supported is False and Difficulty.MEDIUM in style.difficulty_range:
            logger.info("live job %s: hard unsupported (%s); generating medium", job.id, reason)
            difficulty = Difficulty.MEDIUM
            job.difficulty = difficulty
        elif supported is False:
            return "The book passage for this subtopic cannot support a harder question."

    rules = [
        CustomRule.from_row(rule)
        for rule in CustomJudgeRepository(session).list_for_version(version.id, enabled_only=True)
    ]
    spec = build_question_spec(
        session,
        curriculum_version_id=version.id,
        question_type=style.question_type,
        difficulty=difficulty,
        source_chunk_ids=[chunk_id],
        target_subtopic_id=job.subtopic_id,
        style_id=style.id,
    )
    examples = accepted_examples(
        session,
        version.id,
        (job.subtopic_id, difficulty),
        style.question_type,
        chunk_id=chunk_id,
        embedder=embedder,
    )
    # End the read phase (cached vectors, a lowered difficulty) before the model calls:
    # an open write would hold SQLite's lock through them (TASK-140).
    session.commit()
    question = GenerationService(session, client=client).generate_round_question(
        spec,
        version=version,
        round_id=None,
        rules=rules,
        examples=examples,
        run_id=new_run_id(),
        duplicates=DuplicateChecker(session, embedder, persist_cache=False),
        judges=LIVE_JUDGES,
    )
    if question is None:
        return "None of the drafts passed the professor's checks."
    question.live_generated = True
    session.flush()
    return question


def run_live_job(
    job_id: int,
    *,
    client: StructuredLLMClient | None = None,
    embedder: Embedder | None = None,
    session_factory: Callable[[], Session] | None = None,
) -> None:
    """Background body: generate the job's question and record the outcome.

    Opens its own session. Claims the job ``QUEUED`` -> ``RUNNING`` so a repeated task is
    harmless, then ends ``DONE`` with ``question_id`` or ``FAILED`` with ``error``. Never
    raises out of the task.
    """
    if session_factory is None:
        from app.persistence.database import get_session_factory

        session_factory = get_session_factory()
    session = session_factory()
    try:
        claimed = session.execute(
            update(LiveQuestionJobRow)
            .where(
                LiveQuestionJobRow.id == job_id,
                LiveQuestionJobRow.status == RoundStatus.QUEUED,
            )
            .values(status=RoundStatus.RUNNING, started_at=datetime.now(UTC))
        )
        if claimed.rowcount != 1:
            session.rollback()
            return
        session.commit()
        job = LiveQuestionJobRepository(session).get(job_id)
        outcome = _generate(
            session,
            job,
            client=client,
            embedder=embedder if embedder is not None else default_embedder(),
        )
        if isinstance(outcome, str):
            job.status = RoundStatus.FAILED
            job.error = outcome
        else:
            job.status = RoundStatus.DONE
            job.question_id = outcome.id
        job.finished_at = datetime.now(UTC)
        session.commit()
    except Exception as exc:
        logger.exception("live job %s failed", job_id)
        session.rollback()
        message = (
            exc.message
            if isinstance(exc, AdaptiveTrainerError)
            and not isinstance(exc, InvalidQuestionSpecError)
            else "Something went wrong while generating your question."
        )
        try:
            job = LiveQuestionJobRepository(session).get(job_id)
            job.status = RoundStatus.FAILED
            job.error = message
            job.finished_at = datetime.now(UTC)
            session.commit()
        except Exception:
            logger.exception("live job %s: could not record the failure", job_id)
            session.rollback()
    finally:
        session.close()


__all__ = [
    "LiveTarget",
    "next_for_session",
    "plan_target",
    "prefetch_next",
    "prepare_next",
    "run_live_job",
]

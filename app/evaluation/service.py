"""Advisory metric judges per question, each with its own bounded retries.

Which judges run is ``settings.judge_metrics_enabled`` (docs/QUESTION_SETUP_PLAN.md); the
others are absent from the stored evaluation, not failed.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.config import get_settings
from app.domain.enums import Difficulty, JudgeMetricId
from app.domain.questions import Question
from app.errors import (
    AdaptiveTrainerError,
    LLMRequestError,
    MalformedModelOutputError,
    NotFoundError,
)
from app.evaluation.judge_prompts import effective_rubric_version, resolve_system_prompts
from app.evaluation.prompts import (
    JudgeContext,
    build_user_prompt,
    has_figure,
    judge_stimulus_fields,
    with_figure_guide,
    with_figure_rubric,
)
from app.evaluation.schema import (
    RESPONSE_MODEL_FOR,
    DifficultyVerdict,
    GeneratabilityVerdict,
    IssuesVerdict,
    MetricResult,
    PedagogicalEvaluation,
    SubtopicVerdict,
    evaluation_from_metrics,
    failed_metric,
    humanize_judge_error_detail,
    result_from_difficulty,
    result_from_generatability,
    result_from_issues,
    result_from_subtopic,
)
from app.ingestion import SourceRetrieval
from app.llm import StructuredLLMClient, get_structured_client
from app.persistence.repositories import CurriculumRepository
from app.settings_store import ModelRole
from app.subjects import profile_for_version

JUDGE_MAX_ATTEMPTS = 3


def build_judge_context(session: Session, question: Question) -> JudgeContext:
    """Gather the question, its cited chunks and the approved taxonomy.

    Shared by the synchronous judges below and by the bulk re-run in
    :mod:`app.evaluation.batch_service` (ADR-030). The batch path builds its own
    request bodies, but it must not build its own context: two copies would be
    free to drift, and a re-run would then answer a different question from the
    one the stored evaluation answered.

    Raises:
        AdaptiveTrainerError: if the question's sources or taxonomy cannot be
            resolved. Callers turn that into failed metrics.
    """
    retrieval = SourceRetrieval(session)
    content = question.content or {}
    artifact: dict[str, object] = {
        "prompt": question.prompt,
        "question_type": question.question_type.value if question.question_type else None,
        "difficulty": question.difficulty.value,
        "reference_solution": question.reference_solution,
        "tests": question.tests,
        "content": content,
    }
    if question.blueprint_id is not None:
        artifact["blueprint_id"] = question.blueprint_id
    # Judges read stimuli and figures as text (ADR-080, ADR-086); the raw spec (or a stored
    # file key) moves out of ``content`` so each is given once.
    artifact.update(judge_stimulus_fields(content))
    sources = []
    for chunk_id in _source_chunk_ids(question):
        chunk, text = retrieval.grounding(chunk_id)
        sources.append({"chunk_id": chunk_id, "citation": chunk.citation(), "text": text})

    version = CurriculumRepository(session).get_with_tree(question.curriculum_version_id)
    taxonomy = [
        {
            "topic_id": topic.id,
            "topic_name": topic.name,
            "subtopics": [
                {
                    "subtopic_id": subtopic.id,
                    "name": subtopic.name,
                    "description": subtopic.description,
                }
                for subtopic in topic.subtopics
            ],
        }
        for topic in version.topics
    ]
    topic = next((row for row in version.topics if row.id == question.topic_id), None)
    if topic is None:
        raise NotFoundError(
            "Question topic is not in its curriculum version.",
            detail=f"topic_id={question.topic_id}, curriculum_version_id={version.id}",
        )
    by_id = {subtopic.id: subtopic for subtopic in topic.subtopics}
    missing = [sid for sid in question.subtopic_ids if sid not in by_id]
    if missing or not question.subtopic_ids:
        raise NotFoundError(
            "Question subtopics are not in its topic.",
            detail=f"subtopic_ids={question.subtopic_ids}, topic_id={topic.id}",
        )

    return JudgeContext(
        question_artifact=artifact,
        source_sections=sources,
        taxonomy=taxonomy,
        claimed_taxonomy={
            "topic_id": topic.id,
            "topic_name": topic.name,
            "subtopics": [
                {"subtopic_id": sid, "name": by_id[sid].name} for sid in question.subtopic_ids
            ],
        },
        requested_difficulty=question.difficulty.value,
        requested_question_type=(question.question_type.value if question.question_type else None),
    )


def result_from_verdict(metric: JudgeMetricId, verdict: object, question: Question) -> MetricResult:
    """Score one judge's answer against what the generator claimed.

    Lives beside the judges rather than inside the schema because scoring needs
    the question, and the schema deliberately knows nothing about one.
    """
    match verdict:
        case IssuesVerdict():
            return result_from_issues(verdict)
        case SubtopicVerdict():
            return result_from_subtopic(
                verdict,
                claimed=list(question.subtopic_ids),
                topic_id=question.topic_id or -1,
            )
        case DifficultyVerdict():
            return result_from_difficulty(verdict, requested=Difficulty(question.difficulty))
        case GeneratabilityVerdict():
            return result_from_generatability(verdict)
    msg = f"No scoring rule for {metric.value}"
    raise TypeError(msg)


def enabled_metrics() -> list[JudgeMetricId]:
    """The metric judges new evaluations run, in ``JudgeMetricId`` order."""
    enabled = set(get_settings().judge_metrics_enabled)
    return [metric for metric in JudgeMetricId if metric.value in enabled]


class PedagogicalJudge:
    """Run the enabled metric judges over one question."""

    def __init__(
        self,
        session: Session,
        *,
        client: StructuredLLMClient | None = None,
        snapshot_id: int | None = None,
        memory_as_of: datetime | None = None,
    ) -> None:
        self._session = session
        # Temperature 0: a judge is an instrument, and E1 measured the provider
        # default flipping 20% of verdicts between runs (ADR-042).
        self._client = client or get_structured_client(
            role=ModelRole.JUDGES, temperature=get_settings().judge_temperature
        )
        # Resolved once per judge and subject, not per metric: all four answers belong to
        # one panel, and re-reading between them could straddle a professor's edit.
        self._panels: dict[str, tuple[dict[JudgeMetricId, str], str]] = {}
        self._snapshot_id = snapshot_id
        self._memory_as_of = memory_as_of

    def _panel(self, question: Question) -> tuple[dict[JudgeMetricId, str], str]:
        """The prompts and rubric version for the subject of this question's course."""
        profile = profile_for_version(self._session, question.curriculum_version_id)
        if profile.personal_key not in self._panels:
            snapshot_id = self._snapshot_id
            if snapshot_id is None:
                from app.evaluation.judge_memory import latest_promoted

                current = latest_promoted(self._session, profile.personal_key)
                snapshot_id = current.id if current is not None else None
            self._panels[profile.personal_key] = (
                resolve_system_prompts(self._session, profile=profile),
                effective_rubric_version(self._session, profile=profile, snapshot_id=snapshot_id),
            )
        return self._panels[profile.personal_key]

    def evaluate(self, question: Question) -> PedagogicalEvaluation:
        """Return one evaluation, with a failed judge recorded rather than raised.

        A judge that cannot answer never blocks the question: the professor sees
        the metrics that did come back and reviews it anyway.
        """
        model = self._client.description
        prompts, rubric_version = self._panel(question)
        rubric_version = with_figure_rubric(rubric_version, figure=has_figure(question.content))
        # Read per call, not at construction: the panel is configuration, and a judge
        # built before a settings change must not keep running the old one.
        panel = enabled_metrics()
        try:
            context = build_judge_context(self._session, question)
        except (AdaptiveTrainerError, LookupError, TypeError, ValueError) as exc:
            detail = humanize_judge_error_detail(_error_detail(exc))
            return evaluation_from_metrics(
                [failed_metric(metric, detail=detail) for metric in panel],
                question_id=question.id,
                judge_model=model,
                rubric_version=rubric_version,
                expected=panel,
            )

        metrics = [self._run_metric(metric, context, question, prompts[metric]) for metric in panel]
        return evaluation_from_metrics(
            metrics,
            question_id=question.id,
            judge_model=model,
            rubric_version=rubric_version,
            expected=panel,
        )

    def section_supports(
        self,
        *,
        curriculum_version_id: int,
        difficulty: str,
        question_type: str,
        section_text: str,
        citation: str,
        target: str | None = None,
    ) -> tuple[bool | None, str]:
        """Whether this lesson can support a question of this difficulty and type.

        The generatability judge sees the section, the difficulty, the type and, for a round
        target, the skill it must assess (``target``); not a question. ``None`` means it
        could not answer. The caller generates anyway, so a judge outage does not skip the cell.
        """
        profile = profile_for_version(self._session, curriculum_version_id)
        if profile.personal_key not in self._panels:
            self._panels[profile.personal_key] = (
                resolve_system_prompts(self._session, profile=profile),
                effective_rubric_version(self._session, profile=profile),
            )
        prompts, _rubric = self._panels[profile.personal_key]
        context = JudgeContext(
            question_artifact={},
            source_sections=[{"citation": citation, "text": section_text}],
            taxonomy=[],
            claimed_taxonomy={},
            requested_difficulty=difficulty,
            requested_question_type=question_type,
            requested_target=target,
        )
        prompt = build_user_prompt(JudgeMetricId.GENERATABILITY, context)
        system = prompts[JudgeMetricId.GENERATABILITY]
        last = "The generatability judge could not answer."
        for _ in range(JUDGE_MAX_ATTEMPTS):
            try:
                verdict = self._client.complete_structured(
                    system=system,
                    prompt=prompt,
                    response_model=GeneratabilityVerdict,
                )
                return bool(verdict.should_have_generated), verdict.rationale
            except (LLMRequestError, MalformedModelOutputError) as exc:
                last = humanize_judge_error_detail(str(exc.detail or exc))
        return None, last

    def _run_metric(
        self, metric: JudgeMetricId, context: JudgeContext, question: Question, system: str
    ) -> MetricResult:
        """One judge, retried on transport and shape failures alike."""
        if metric is JudgeMetricId.ISSUES:
            system = with_figure_guide(system, figure=has_figure(question.content))
        system = self._compose(metric, question, system)
        prompt = build_user_prompt(metric, context)
        last_detail = "unknown"
        for _ in range(JUDGE_MAX_ATTEMPTS):
            try:
                verdict = self._client.complete_structured(
                    system=system,
                    prompt=prompt,
                    response_model=RESPONSE_MODEL_FOR[metric],
                )
                return result_from_verdict(metric, verdict, question)
            except (LLMRequestError, MalformedModelOutputError) as exc:
                last_detail = humanize_judge_error_detail(str(exc.detail or exc))
        return failed_metric(metric, detail=last_detail)

    def _compose(self, metric: JudgeMetricId, question: Question, system: str) -> str:
        """Render this judge's frozen guidelines and nearest cases onto ``system``."""
        if metric is JudgeMetricId.GENERATABILITY:
            return system
        from app.evaluation.judge_memory import compose_judge_system, latest_promoted
        from app.persistence.models import JudgeMemorySnapshotRow

        profile = profile_for_version(self._session, question.curriculum_version_id)
        snapshot = None
        if self._snapshot_id is not None:
            snapshot = self._session.get(JudgeMemorySnapshotRow, self._snapshot_id)
        elif self._memory_as_of is None:
            snapshot = latest_promoted(self._session, profile.personal_key)
        return compose_judge_system(
            self._session,
            metric,
            profile,
            question=question,
            snapshot=snapshot,
            base=system,
            created_before=self._memory_as_of,
        )


def _source_chunk_ids(question: Question) -> list[str]:
    """Collect unique source chunk ids in frozen-request order, then content order."""
    chunk_ids: list[str] = []
    for payload, key in (
        (question.spec or {}, "source_chunk_ids"),
        (question.content or {}, "sources"),
    ):
        values = payload.get(key)
        if key == "sources" and isinstance(values, list):
            values = [source.get("chunk_id") for source in values if isinstance(source, dict)]
        if isinstance(values, list):
            for value in values:
                if isinstance(value, str) and value not in chunk_ids:
                    chunk_ids.append(value)
    return chunk_ids


def _error_detail(exc: Exception) -> str:
    """Return a short professor-facing diagnostic for persisted failures."""
    detail = getattr(exc, "detail", None) or str(exc) or type(exc).__name__
    return str(detail)

"""Request and response models for the JSON API.

These are the API's contract, deliberately separate from the ORM rows and from
the domain models. A column rename must not silently change the shape a client
depends on, so every response is built by an explicit ``from_row`` constructor
rather than by ``from_attributes`` over a mapped class.

Enum-valued fields serialise as their string value because every enum in
:mod:`app.domain.enums` is a ``StrEnum``.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.assessment.blueprints import BlueprintGroup, GenerationMode
from app.assessment.catalog import (
    LEGACY_SUBJECT,
    capabilities_for,
    course_question_types,
)
from app.calibration import (
    MIN_PANEL_SAMPLE,
    AgreementTrend,
    CalibrationLabel,
    CalibrationPair,
    CalibrationReport,
    DifficultyConfusion,
    JudgeScorecardReport,
    MetricAgreement,
    QuadrantCell,
    QuadrantCounts,
    SubtopicConfusion,
    TypeCalibration,
)
from app.config import LLMRoute
from app.coverage import CoverageReport, SubtopicCoverage, TopicCoverage
from app.curriculum import (
    DESCRIPTION_MAX_LENGTH,
    LABEL_MAX_LENGTH,
    NAME_MAX_LENGTH,
    CurriculumUsage,
    FieldLimit,
)
from app.curriculum.display import DisplayExtractionMetadata, DisplayProposalWarning
from app.domain.books import ExtractionWarning
from app.domain.chunks import Chunk
from app.domain.enums import (
    BookStatus,
    ConceptConfidence,
    CurriculumItemStatus,
    CurriculumStatus,
    CustomJudgeKind,
    Difficulty,
    EvaluationTrigger,
    GeneratorKind,
    GuidanceLevel,
    GuidelineStatus,
    JudgeBatchStatus,
    JudgeMetricId,
    MasteryBand,
    QuestionKind,
    QuestionStatus,
    QuestionType,
    RejectionReason,
    ReviewDecision,
    RoundStatus,
    SourceFormat,
    TutorialBlockStatus,
    TutorialRenderer,
    VideoAvailability,
)
from app.domain.feedback import REJECTION_REASON_LABELS
from app.domain.questions import GenerationAttempt, QuestionCheck
from app.evaluation import IngestResult, PedagogicalEvaluation, SubmissionResult
from app.evaluation.custom import CustomJudgeResult
from app.evaluation.trust import TrustReport
from app.figures import Figure
from app.generation import ChunkQuestionRequest, PlannedQuestion
from app.persistence.models import (
    BookRow,
    CourseRow,
    CurriculumVersionRow,
    CustomJudgeRow,
    GenerationRoundRow,
    JudgeBatchRunRow,
    MemoryGuidelineRow,
    ProfessorReviewRow,
    QuestionEvaluationRow,
    QuestionRow,
    QuestionSetupRow,
    QuestionSetVersionRow,
    ReviewOutcomeRow,
    StudentAttemptRow,
    StudentRow,
    SubtopicEvidenceRow,
    SubtopicRow,
    TopicRow,
    TrainingSessionRow,
)
from app.responses.base import ResponseKind
from app.retrieval.chunks import RetrievedChunk
from app.settings_store import ModelRole
from app.stimuli.schema import Stimulus, StimulusKind
from app.styles import CellTarget, QuestionStyle, SetupSuggestion
from app.tutorials.schema import TutorialRecipe


class EnumOption(BaseModel):
    """One selectable enum value plus the label a UI should show for it."""

    value: str
    label: str


def _options(values: Any, labels: dict[Any, str] | None = None) -> list[EnumOption]:
    return [
        EnumOption(
            value=str(value),
            label=(labels or {}).get(value) or str(value).replace("_", " ").capitalize(),
        )
        for value in values
    ]


def _built_question_types() -> list[QuestionType]:
    from app.question_types import implemented_types

    return implemented_types()


# --------------------------------------------------------------------------- system


class HealthResponse(BaseModel):
    """Liveness, including a real database round-trip."""

    status: str
    version: str
    environment: str
    database_ok: bool
    llm_configured: bool
    llm_status: str


class ConfigResponse(BaseModel):
    """Everything a client needs to render forms without hard-coding enums."""

    app_name: str
    version: str
    environment: str
    llm_configured: bool
    llm_status: str
    llm_model: str
    embedding_model: str
    taxonomy_schema_version: str
    supported_book_extensions: list[str]
    max_book_upload_mb: int
    difficulties: list[EnumOption]
    question_types: list[EnumOption]
    question_statuses: list[EnumOption]
    review_decisions: list[EnumOption]
    rejection_reasons: list[EnumOption]
    #: How many judge calls one generated question costs. A client pricing a
    #: generation run needs this; deriving it from a hard-coded four in the UI
    #: would silently go wrong the day a fifth metric is added (ADR-031).
    judge_calls_per_question: int

    @classmethod
    def build(
        cls,
        *,
        app_name: str,
        version: str,
        environment: str,
        llm_configured: bool,
        llm_status: str,
        llm_model: str,
        embedding_model: str,
        taxonomy_schema_version: str,
        supported_book_extensions: tuple[str, ...],
        max_book_upload_mb: int,
    ) -> ConfigResponse:
        return cls(
            app_name=app_name,
            version=version,
            environment=environment,
            llm_configured=llm_configured,
            llm_status=llm_status,
            llm_model=llm_model,
            embedding_model=embedding_model,
            taxonomy_schema_version=taxonomy_schema_version,
            supported_book_extensions=list(supported_book_extensions),
            max_book_upload_mb=max_book_upload_mb,
            difficulties=_options(Difficulty),
            # Built types only: an enum value whose module has not landed is not offered.
            question_types=_options(_built_question_types()),
            question_statuses=_options(QuestionStatus),
            review_decisions=_options(ReviewDecision),
            rejection_reasons=_options(RejectionReason, REJECTION_REASON_LABELS),
            judge_calls_per_question=len(JudgeMetricId),
        )


class CountsResponse(BaseModel):
    """Dashboard counts, one per section."""

    books: int
    curriculum_versions: int
    questions: int
    reviews: int
    #: Question types with an instruction learned from reviews (ADR-033).
    learned_instructions: int
    students: int


# --------------------------------------------------------------------------- books


class TaxonomyDraftRequest(BaseModel):
    """What the professor tells the AI about the taxonomy they want (ADR-052)."""

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=4000)
    audience: str = Field(default="", max_length=1000)
    #: Topics or outcomes that must appear, one per line; a pasted syllabus works.
    must_cover: str = Field(default="", max_length=8000)
    leave_out: str = Field(default="", max_length=2000)
    #: A preset, used when neither count below is given.
    size: Literal["compact", "standard", "detailed"] = "standard"
    #: The professor's own numbers; the AI is asked to match them exactly.
    topic_count: int | None = Field(default=None, ge=1, le=20)
    subtopic_count: int | None = Field(default=None, ge=1, le=80)

    @model_validator(mode="after")
    def _counts_fit(self) -> TaxonomyDraftRequest:
        if (
            self.topic_count is not None
            and self.subtopic_count is not None
            and self.subtopic_count < self.topic_count
        ):
            raise ValueError("Every topic needs at least one subtopic.")
        return self


class TaxonomyDraftResponse(BaseModel):
    """An AI-proposed taxonomy that has not been saved (ADR-052)."""

    #: Provider and model that drafted it, e.g. "openrouter/openai/gpt-4o".
    drafted_by: str
    document: dict[str, Any]
    #: The model's chapter-by-chapter notes, written before the taxonomy.
    analysis: str
    #: Parts of the course the app cannot teach or check, left out of the taxonomy (ADR-077).
    out_of_scope: list[str] = Field(default_factory=list)


class CourseOut(BaseModel):
    """One course, with how much has been built in it so far."""

    id: int
    name: str
    description: str | None
    created_at: datetime
    book_count: int = 0
    curriculum_version_count: int = 0
    question_count: int = 0
    #: Subject preset id (``app.assessment.catalog``); the legacy subject when none was recorded.
    subject: str
    #: The question types the AI may generate for this course.
    question_types: list[str]
    #: Worked out from ``question_types``; never chosen directly (ADR-054).
    capabilities: list[str]
    #: Whether new questions may carry a figure (ADR-080).
    figures_enabled: bool = True
    #: The blueprints enabled for the course (ADR-086); ``None`` for a course that chose none.
    allowed_blueprints: list[str] | None = None
    #: The question-type mix (ADR-101): type id -> 1 (fewer) .. 5 (more). A type not listed
    #: sits at 3, the middle.
    question_type_weights: dict[str, int] = Field(default_factory=dict)

    @classmethod
    def from_row(cls, row: CourseRow, counts: tuple[int, int, int] = (0, 0, 0)) -> CourseOut:
        books, versions, questions = counts
        subject = row.subject or LEGACY_SUBJECT
        types = course_question_types(row.subject, row.question_types)
        return cls(
            id=row.id,
            name=row.name,
            description=row.description,
            created_at=row.created_at,
            book_count=books,
            curriculum_version_count=versions,
            question_count=questions,
            subject=subject,
            question_types=types,
            capabilities=capabilities_for(types),
            figures_enabled=row.figures_enabled,
            allowed_blueprints=list(row.allowed_blueprints)
            if row.allowed_blueprints is not None
            else None,
            question_type_weights={
                key: int(value) for key, value in (row.question_type_weights or {}).items()
            },
        )


class MostMissedOut(BaseModel):
    subtopic: str
    topic: str
    miss_rate: float
    attempts: int


class CourseProgressOut(BaseModel):
    """One course card on the course list: what is built, and what is next."""

    course: CourseOut
    owner_email: str | None
    owned_by_you: bool
    proposed_curriculum_count: int
    approved_question_count: int
    awaiting_review_count: int
    question_set_count: int
    student_count: int
    coverage: float | None
    avg_mastery: float | None
    most_missed: MostMissedOut | None
    #: Setup steps in build order, each done or not.
    setup: list[SetupStepOut]


class SetupStepOut(BaseModel):
    key: str
    done: bool


class ActivityEventOut(BaseModel):
    kind: str
    text: str
    at: datetime
    course_id: int | None
    course_name: str | None


class CoursesOverviewResponse(BaseModel):
    courses: list[CourseProgressOut]
    activity: list[ActivityEventOut]


class CapabilityOut(BaseModel):
    id: str
    label: str
    description: str
    deterministic: bool
    built: bool


class QuestionTypeOut(BaseModel):
    id: str
    label: str
    widget: str
    group: str
    graded_by: list[str]
    also_needs: list[str]
    #: Built end to end and its graders exist: a professor may pick it.
    offerable: bool
    #: Graded by AI only, so its scores never count toward mastery.
    ai_graded: bool


class QuestionTypeGroupOut(BaseModel):
    id: str
    title: str
    hint: str


class SubjectPresetOut(BaseModel):
    id: str
    label: str
    description: str
    #: Offerable types ticked by default.
    default_types: list[str]
    #: Default types that are not built yet, shown as "coming soon".
    coming_soon_types: list[str]
    primary_groups: list[str]
    #: An example question per type id, in this subject's terms.
    examples: dict[str, str]
    #: Whether the subject has a question style library. Question setup offers only library
    #: (and course-added) styles, so a course of a subject without one cannot set up questions.
    ready: bool = True


class BlueprintOut(BaseModel):
    """One registered question blueprint (ADR-086): what the student reads and answers with."""

    id: str
    label: str
    group: BlueprintGroup
    stimulus: StimulusKind
    response: ResponseKind
    mode: GenerationMode
    when_to_use: str
    verified_by: str
    #: Its response's grader is built in this install: a new course may enable it.
    offerable: bool


class BlueprintGroupOut(BaseModel):
    """A heading of the blueprint catalog, with its blueprints in catalog order."""

    id: BlueprintGroup
    title: str
    hint: str
    blueprints: list[BlueprintOut]


class AssessmentCatalogResponse(BaseModel):
    """What a course can assess: the registry option D's course creation reads."""

    capabilities: list[CapabilityOut]
    question_types: list[QuestionTypeOut]
    groups: list[QuestionTypeGroupOut]
    subjects: list[SubjectPresetOut]
    #: The blueprint catalog (ADR-086), grouped; a new course enables the offerable ones.
    blueprint_groups: list[BlueprintGroupOut] = Field(default_factory=list)


class CourseListResponse(BaseModel):
    courses: list[CourseOut]


class CourseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    #: A subject preset id. Omitted: the legacy Intro Python subject.
    subject: str | None = Field(default=None, max_length=50)
    #: The question types to allow. Omitted: the subject's defaults. Each must be offerable.
    question_types: list[str] | None = None
    #: The blueprints to enable (ADR-086). Omitted: every offerable blueprint. Each must be
    #: offerable; an empty list is refused.
    allowed_blueprints: list[str] | None = None

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("A course needs a name.")
        return clean


class CourseUpdate(BaseModel):
    """Omitted fields are left as they are."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    #: The question types to allow; each must be offerable. The capabilities follow (ADR-054).
    question_types: list[str] | None = None
    #: A subject preset id. Allowed only while the course has no questions and no styles of its
    #: own, because both are stored under the subject's key (ADR-056). Without
    #: ``question_types``, the course takes the subject's default types.
    subject: str | None = Field(default=None, max_length=50)
    #: Off, new questions are written without figures (ADR-080); existing ones keep theirs.
    figures_enabled: bool | None = None
    #: The question-type mix (ADR-101), type id -> 1 (fewer) .. 5 (more); replaces the stored
    #: mix. It steers questions generated from now on; existing questions are untouched.
    question_type_weights: dict[str, Annotated[int, Field(ge=1, le=5)]] | None = None


class BookSummary(BaseModel):
    """One book, without its structure."""

    id: int
    title: str
    author: str | None
    status: BookStatus
    source_format: SourceFormat
    original_filename: str
    source_filename: str | None
    producer: str | None
    page_count: int | None
    file_size_bytes: int | None
    notes: str | None
    warning_count: int
    defect_count: int
    created_at: datetime
    imported_at: datetime | None
    #: A YouTube source only (Task 30).
    video_id: str | None = None
    video_availability: VideoAvailability | None = None
    availability_checked_at: datetime | None = None

    @classmethod
    def from_row(cls, row: BookRow) -> BookSummary:
        warnings = row.warnings or []
        return cls(
            id=row.id,
            title=row.title,
            author=row.author,
            status=row.status,
            source_format=row.source_format,
            original_filename=row.original_filename,
            source_filename=row.source_filename,
            producer=row.producer,
            page_count=row.page_count,
            file_size_bytes=row.file_size_bytes,
            notes=row.notes,
            warning_count=len(warnings),
            defect_count=sum(1 for warning in warnings if warning.is_defect),
            created_at=row.created_at,
            imported_at=row.imported_at,
            video_id=row.video_id,
            video_availability=row.video_availability,
            availability_checked_at=row.availability_checked_at,
        )


class BookDetail(BaseModel):
    """One book with its chunk count and import warnings."""

    book: BookSummary
    #: Chunks in the current version; ``current_version`` is ``None`` for a book imported
    #: before chunks existed (re-import it to chunk it).
    chunk_count: int = 0
    current_version: int | None = None
    warnings: list[ExtractionWarning]
    #: Questions generated from this book's chunks (any version). Deleting the book would
    #: strand their grounding citation, so the count is shown before it happens.
    grounded_question_count: int = 0


class BookListResponse(BaseModel):
    books: list[BookSummary]
    total: int


class BookMetadataUpdate(BaseModel):
    """A professor's edit to a book's labels.

    Structure is declared by the imported document and is never edited here, so
    this carries only what the row is labelled with. An omitted field is left
    alone; an empty string clears ``author`` or ``notes``.
    """

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=500)
    author: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=5000)


class BookDeletion(BaseModel):
    """What a completed delete removed, and what it cost."""

    deleted_book_id: int
    #: Questions whose stored grounding now cites sections that no longer exist.
    stranded_question_count: int


class SubtopicSummary(BaseModel):
    """One approved subtopic: the unit the adaptive engine tracks weakness for."""

    id: int
    topic_id: int
    stable_id: str | None
    name: str
    description: str | None
    position: int
    review_status: CurriculumItemStatus

    @classmethod
    def from_row(cls, row: SubtopicRow) -> SubtopicSummary:
        return cls(
            id=row.id,
            topic_id=row.topic_id,
            stable_id=row.stable_id,
            name=row.name,
            description=row.description,
            position=row.position,
            review_status=row.review_status,
        )


class TopicOut(BaseModel):
    """One topic: the unit BKT tracks mastery for."""

    id: int
    curriculum_version_id: int
    stable_id: str | None
    name: str
    description: str | None
    position: int
    review_status: CurriculumItemStatus
    subtopics: list[SubtopicSummary]

    @classmethod
    def from_row(cls, row: TopicRow) -> TopicOut:
        return cls(
            id=row.id,
            curriculum_version_id=row.curriculum_version_id,
            stable_id=row.stable_id,
            name=row.name,
            description=row.description,
            position=row.position,
            review_status=row.review_status,
            subtopics=[SubtopicSummary.from_row(item) for item in row.subtopics],
        )


class CurriculumVersionSummary(BaseModel):
    """One curriculum version, without its tree."""

    id: int
    label: str
    status: CurriculumStatus
    generated_by: str | None
    source_book_ids: list[int]
    created_at: datetime
    approved_at: datetime | None
    #: Free: every caller eager-loads topics already.
    topic_count: int
    #: Cannot be derived from the row, so it is a required keyword rather than a
    #: defaulted one -- a default of zero would render a populated version as empty.
    subtopic_count: int

    @classmethod
    def from_row(
        cls, row: CurriculumVersionRow, *, subtopic_count: int
    ) -> CurriculumVersionSummary:
        return cls(
            id=row.id,
            label=row.label,
            status=row.status,
            generated_by=row.generated_by,
            source_book_ids=list(row.source_book_ids or []),
            created_at=row.created_at,
            approved_at=row.approved_at,
            topic_count=len(row.topics),
            subtopic_count=subtopic_count,
        )


class CurriculumVersionDetail(BaseModel):
    """One curriculum version with its Topic -> Subtopic hierarchy."""

    version: CurriculumVersionSummary
    topic_count: int
    subtopic_count: int
    topics: list[TopicOut]
    books: list[BookSummary]
    extraction_metadata: DisplayExtractionMetadata | None
    warnings: list[DisplayProposalWarning]
    #: What deleting this version would strand. On the page that offers the
    #: delete, because the count is only useful before the decision (ADR-045).
    usage: CurriculumVersionUsage


class CurriculumListResponse(BaseModel):
    versions: list[CurriculumVersionSummary]
    approved_version_id: int | None
    latest_version_id: int | None
    total: int


class SubtopicEvidenceOut(BaseModel):
    """Legacy textbook evidence for a subtopic. Taxonomy uploads carry none."""

    id: int
    book_id: int
    #: Set on evidence written since chunks; ``section_id`` on older evidence.
    chunk_id: str | None
    section_id: int | None
    candidate_label: str
    definition: str | None
    citation: str
    quotes: list[str]

    @classmethod
    def from_row(cls, row: SubtopicEvidenceRow) -> SubtopicEvidenceOut:
        return cls(
            id=row.id,
            book_id=row.book_id,
            chunk_id=row.chunk_id,
            section_id=row.section_id,
            candidate_label=row.candidate_label,
            definition=row.definition,
            citation=row.citation,
            quotes=list(row.quotes or []),
        )


class SubtopicDetail(BaseModel):
    """One subtopic with its parent topic and any legacy evidence."""

    subtopic: SubtopicSummary
    topic: SubtopicParent
    curriculum_version_id: int
    is_taxonomy_upload: bool
    candidate_labels: list[str]
    grouping_reason: str | None
    confidence: ConceptConfidence | None
    evidence: list[SubtopicEvidenceOut]
    book_count: int


class FieldLimitOut(BaseModel):
    """One field of the taxonomy contract, and the bounds the validator enforces.

    Published structurally as well as inside the prompt, so a form can bind its
    input limits to the contract rather than hard-coding them.
    """

    path: str
    required: bool
    kind: str
    min_length: int | None
    max_length: int | None
    meaning: str

    @classmethod
    def from_limits(cls, limits: Iterable[FieldLimit]) -> list[FieldLimitOut]:
        return [
            cls(
                path=limit.path,
                required=limit.required,
                kind=limit.kind,
                min_length=limit.min_length,
                max_length=limit.max_length,
                meaning=limit.meaning,
            )
            for limit in limits
        ]


class TaxonomyDocumentGuide(BaseModel):
    """Everything a professor needs to obtain a valid taxonomy document.

    The prompt, the example and the field reference are rendered from the
    taxonomy contract itself, so a client that shows them cannot describe a
    document the validator would refuse.
    """

    schema_version: str
    supported_extensions: list[str]
    max_upload_mb: int
    #: The copy-and-paste instruction for an assistant. Advisory: it grants
    #: nothing, and the upload is still validated in full.
    prompt: str
    example_json: str
    fields: list[FieldLimitOut]
    #: A book's uploaded document is retained; a taxonomy's is not, so the
    #: professor's copy is the only copy and a client must not offer a download.
    retains_upload: bool = False


class CurriculumVersionLabelUpdate(BaseModel):
    """A professor's edit to a curriculum version's label.

    The tree is edited through ``PUT .../tree`` (ADR-050) and is never changed here,
    and neither is the version's status: which taxonomy the product is grounded in
    changes by uploading one, not by editing a row (ADR-021).
    """

    model_config = ConfigDict(extra="forbid")

    label: str = Field(max_length=LABEL_MAX_LENGTH)


class CurriculumItemLabelUpdate(BaseModel):
    """A professor's edit to one topic's or subtopic's display name.

    Only the two label fields exist here, so moving a subtopic between topics,
    reordering, or rewriting a stable id is not refused -- it is inexpressible.
    An omitted field is left alone; an empty description clears it.
    """

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=NAME_MAX_LENGTH)
    description: str | None = Field(default=None, max_length=DESCRIPTION_MAX_LENGTH)


class CurriculumVersionUsage(BaseModel):
    """What still points at a curriculum version, and how much is unrepairable."""

    question_count: int
    #: Question-to-subtopic taggings. What coverage counts and what the adaptive
    #: engine draws from, so a stranded one silently unservables its question.
    question_subtopic_link_count: int
    #: Frozen sets built against this version (ADR-036). Deleting is refused
    #: outright while this is non-zero -- ``force`` does not apply.
    question_set_count: int
    #: Students whose measured mastery or weakness names its topics or subtopics.
    student_count: int
    attempt_count: int
    #: Whether ``GET /api/curriculum/approved`` currently returns this version.
    is_approved: bool

    @classmethod
    def from_usage(cls, usage: CurriculumUsage) -> CurriculumVersionUsage:
        return cls(
            question_count=usage.question_count,
            question_subtopic_link_count=usage.question_subtopic_link_count,
            question_set_count=usage.question_set_count,
            student_count=usage.student_count,
            attempt_count=usage.attempt_count,
            is_approved=usage.is_approved,
        )


class CurriculumVersionDeletion(BaseModel):
    """What a completed delete removed, and what it cost."""

    deleted_version_id: int
    deleted_topic_count: int
    deleted_subtopic_count: int
    #: The counts as they stood at deletion. Every one of them now names rows
    #: that no longer exist.
    stranded: CurriculumVersionUsage


class SubtopicParent(BaseModel):
    """The topic a subtopic hangs from, without recursing into its siblings."""

    id: int
    name: str
    description: str | None
    stable_id: str | None

    @classmethod
    def from_row(cls, row: TopicRow) -> SubtopicParent:
        return cls(id=row.id, name=row.name, description=row.description, stable_id=row.stable_id)


# ------------------------------------------------------------------------ questions


class InstructionStamp(BaseModel):
    """Which type instruction produced a question (ADR-040).

    ``generator_label`` names the code path and is always ``base@1``; this names
    the text. Two questions with the same label and different fingerprints were
    written from different instructions.
    """

    source: Literal["learned", "shipped"]
    fingerprint: str
    rule_count: int
    review_count: int

    @classmethod
    def from_context(cls, payload: dict[str, Any] | None) -> InstructionStamp | None:
        """Read the stamp, or ``None`` for a question generated before ADR-040.

        Absent is not "shipped": a question written before the stamp existed
        could have used either, and claiming one would be an invention.
        """
        entry = (payload or {}).get("type_instruction")
        if not isinstance(entry, dict):
            return None
        source = entry.get("source")
        if source not in ("learned", "shipped"):
            return None
        return cls(
            source=source,
            fingerprint=str(entry.get("fingerprint", "")),
            rule_count=int(entry.get("rule_count", 0)),
            review_count=int(entry.get("review_count", 0)),
        )


#: How much of a flagged duplicate's prompt to show without a second fetch.
_DUPLICATE_EXCERPT_CHARS = 160


class PossibleDuplicateOut(BaseModel):
    """One existing question a freshly generated one scored as a likely
    duplicate of (coverage Generate m3). A soft flag, never a gate."""

    question_id: int
    prompt_excerpt: str
    score: float


class QuestionSummary(BaseModel):
    """One generated question, without its solution, tests or reports."""

    id: int
    prompt: str
    kind: QuestionKind
    question_type: QuestionType | None
    #: The registered blueprint (ADR-086); ``None`` for a question written before blueprints.
    blueprint_id: str | None = None
    #: How the student answers (the widget and its review): the blueprint's response, or the
    #: legacy type's. ``None`` for an unregistered blueprint or unknown type.
    response_type: ResponseKind | None = None
    difficulty: Difficulty
    status: QuestionStatus
    curriculum_version_id: int | None
    topic_id: int | None
    subtopic_ids: list[int]
    generator_kind: GeneratorKind
    generator_name: str
    generator_version: str
    generator_label: str
    #: Which instruction wrote it (ADR-040). ``None`` for a question generated
    #: before the stamp existed.
    instruction: InstructionStamp | None
    validation_passed: bool | None
    priority: int
    times_used: int
    is_edited: bool
    #: The question this one was regenerated from with instructor feedback, or
    #: ``None`` for a directly generated question.
    regenerated_from_question_id: int | None
    #: Existing approved/validation-passed questions this one was flagged as a
    #: likely duplicate of (m3). Empty when none, never omitted.
    possible_duplicate_of: list[PossibleDuplicateOut]
    created_at: datetime
    updated_at: datetime | None
    #: Question setup provenance (docs/QUESTION_SETUP_PLAN.md): the library style, the round
    #: and the subtopic the generator was asked for. ``None`` outside setup rounds.
    style_id: str | None = None
    round_id: int | None = None
    target_subtopic_id: int | None = None
    trust_provenance: str | None = None
    #: Generated on demand for a student who had nothing left to answer; that student may
    #: have seen it before the professor did.
    live_generated: bool = False
    #: A judge-rejected draft kept so the professor can say whether they agree (m9).
    audit: bool = False
    audit_metric: str | None = None
    audit_reason: str | None = None
    #: Other models, answering without the key, disagreed with it on the last attempt.
    solve_flag: str | None = None
    #: The question's figure (ADR-080), as students see it; ``None`` when it has none.
    figure: Figure | None = None

    @classmethod
    def from_row(cls, row: QuestionRow) -> QuestionSummary:
        from app.assessment.serving import response_type_of
        from app.question_types import figure_view

        report = row.validation_report
        return cls(
            id=row.id,
            prompt=row.prompt,
            kind=row.kind,
            question_type=row.question_type,
            blueprint_id=row.blueprint_id,
            response_type=response_type_of(row.blueprint_id, row.question_type),
            difficulty=row.difficulty,
            status=row.status,
            curriculum_version_id=row.curriculum_version_id,
            topic_id=row.topic_id,
            subtopic_ids=list(row.subtopic_ids),
            generator_kind=row.generator_kind,
            generator_name=row.generator_name,
            generator_version=row.generator_version,
            generator_label=f"{row.generator_name}@{row.generator_version}",
            instruction=InstructionStamp.from_context(row.personalization_context),
            validation_passed=report.passed if report is not None else None,
            priority=row.priority,
            times_used=row.times_used,
            # Whether the professor changed the text, not whether an original was
            # recorded: ``original_prompt`` is seeded on every generated question,
            # so testing it for None reported every question as edited.
            is_edited=row.prompt != row.original_prompt,
            regenerated_from_question_id=row.regenerated_from_question_id,
            possible_duplicate_of=[
                PossibleDuplicateOut(
                    question_id=flag.similar_question_id,
                    prompt_excerpt=flag.similar_question.prompt[:_DUPLICATE_EXCERPT_CHARS],
                    score=flag.score,
                )
                for flag in row.similarity_flags
            ],
            created_at=row.created_at,
            updated_at=row.updated_at,
            style_id=row.style_id,
            round_id=row.round_id,
            target_subtopic_id=row.target_subtopic_id,
            trust_provenance=row.trust_provenance,
            live_generated=bool(row.live_generated),
            audit=bool(row.audit),
            audit_metric=row.audit_metric,
            audit_reason=row.audit_reason,
            solve_flag=row.solve_flag,
            figure=figure_view(row.content or {}),
        )


class QuestionTaxonomy(BaseModel):
    """Display names for the ids a question carries, resolved where possible."""

    curriculum: str
    topic: str
    #: One entry per claimed subtopic, resolved to a name where possible. A
    #: question can claim several, so this is a list even when it holds one.
    subtopics: list[str]


class PersonalizationEvidence(BaseModel):
    """Which preferences and reviews shaped a personalized question (ADR-025)."""

    preference_ids: list[int]
    review_ids: list[int]
    profile_version: str | None = None


class FigureCopyOut(BaseModel):
    """One copy of a computed-figure question, made by its program for one seed (ADR-080)."""

    ordinal: int
    seed: int
    prompt: str
    reference_solution: str | None
    #: The copy's own content: its answer fields, key and ``figure`` pointer.
    content: dict[str, Any]


class QuestionDetail(BaseModel):
    """One question with everything the review screen needs."""

    question: QuestionSummary
    reference_solution: str | None
    tests: str | None
    spec: dict[str, Any] | None
    content: dict[str, Any] | None
    sources: list[dict[str, Any]]
    taxonomy: QuestionTaxonomy
    validation_passed: bool | None
    validation_checks: list[QuestionCheck]
    #: Every model call that tried to produce this question, oldest first
    #: (ADR-032). More than one means a classification was refused and retried;
    #: a last entry with ``accepted`` false is why the question failed validation.
    generation_attempts: list[GenerationAttempt]
    pedagogical_eval: PedagogicalEvaluation | None
    pedagogical_error_message: str | None
    #: Custom rule judge results of the current evaluation (``app.evaluation.custom``). Empty
    #: until the detail builder fills it (Phase 1, agent C) and for questions judged before
    #: custom judges existed.
    custom_results: list[CustomJudgeResult] = Field(default_factory=list)
    judge_trust: TrustReport | None = None
    personalization: PersonalizationEvidence | None
    original_prompt: str | None
    original_reference_solution: str | None
    original_tests: str | None
    #: The generated figure, once a professor edit has changed it; ``None`` otherwise.
    original_figure: dict[str, Any] | None = None
    reviews: list[ReviewOut]
    #: Judge failures that were kept as borderline rather than retried (m10).
    borderline_notes: list[str] = Field(default_factory=list)
    #: A computed-figure question's copies, in order, for review side by side; empty for any
    #: other question. Professor-only, like ``figure_program``: a student route clears both.
    figure_copies: list[FigureCopyOut] = Field(default_factory=list)
    #: The program that drew the copies.
    figure_program: str | None = None


class QuestionListResponse(BaseModel):
    questions: list[QuestionSummary]
    #: Always the whole bank, so a filtered listing still reports what it omitted.
    status_counts: dict[str, int]
    #: Whole bank too, keyed by curriculum version id as a string; a question
    #: generated before that column existed is counted under ``"none"``.
    curriculum_version_counts: dict[str, int]
    total: int
    #: The status filter that produced ``questions`` (any of these), echoed back so a
    #: client can tell a narrowed listing from a bank that happens to hold only these rows.
    status: list[QuestionStatus] | None = None
    curriculum_version_id: int | None = None
    #: The topic filter (any of these), echoed back like ``status``.
    topic_id: list[int] | None = None
    run_id: str | None = None
    #: The blueprint filter (any of these), echoed back like ``status``.
    blueprint_id: list[str] | None = None


#: Which unreviewed questions the review queue offers. ``scoreable`` restricts
#: the pass to questions the judge has already ruled on, because only those can
#: become a calibration pair -- reviewing the rest teaches the professor's
#: preferences but moves no alignment figure.
ReviewQueueMode = Literal["all", "scoreable"]


class ReviewQueueResponse(BaseModel):
    """The next question to review, with enough counts to show progress."""

    mode: ReviewQueueMode
    total: int
    reviewed: int
    remaining: int
    #: Unreviewed questions carrying a completed judge verdict, ignoring the
    #: cursor: the size of the pool this pass can still add to calibration.
    scoreable_remaining: int
    #: ``None`` once the cursor passes the last match. With ``remaining`` above
    #: zero that means questions were skipped, not that the bank is finished.
    question: QuestionDetail | None


class RegenerateQuestionResponse(BaseModel):
    question_id: int
    regenerated_from_question_id: int
    question: QuestionSummary


class ChunkGenerationSpec(BaseModel):
    """One chunk's instruction on the spec sheet (ADR-044).

    ``easy`` / ``medium`` / ``hard`` are how many questions this chunk should
    produce at each difficulty. ``question_types`` is the set they are drawn from,
    not one question per format: two medium questions with three formats chosen is
    still two questions.
    """

    chunk_id: str
    easy: int = Field(default=0, ge=0, le=20)
    medium: int = Field(default=0, ge=0, le=20)
    hard: int = Field(default=0, ge=0, le=20)
    question_types: list[QuestionType] = Field(default_factory=list)

    def to_request(self) -> ChunkQuestionRequest:
        return ChunkQuestionRequest(
            chunk_id=self.chunk_id,
            counts={
                Difficulty.EASY: self.easy,
                Difficulty.MEDIUM: self.medium,
                Difficulty.HARD: self.hard,
            },
            question_types=tuple(self.question_types),
        )


class GenerateBatchRequest(BaseModel):
    """A per-chunk generation run: many chunks, each with its own instruction."""

    curriculum_version_id: int | None = None
    chunks: list[ChunkGenerationSpec] = Field(min_length=1)
    seed: str | None = None


class PlannedQuestionOut(BaseModel):
    """One question a compiled run will ask for, in the order it will be asked."""

    chunk_id: str
    difficulty: Difficulty
    question_type: QuestionType

    @classmethod
    def from_planned(cls, planned: PlannedQuestion) -> PlannedQuestionOut:
        return cls(
            chunk_id=planned.chunk_id,
            difficulty=planned.difficulty,
            question_type=planned.question_type,
        )


class BatchPlanTotals(BaseModel):
    """What a compiled spec sheet costs, before any model call is made."""

    chunks_specified: int
    questions_to_create: int
    generation_calls: int
    #: ``questions_to_create`` times the number of advisory metrics, because the
    #: judge makes one call per metric per question (ADR-031).
    judge_calls: int
    easy: int
    medium: int
    hard: int
    #: Planned questions that repeat a (chunk, difficulty, format) already planned.
    #: Nothing currently makes a repeat differ from the question it repeats, so the
    #: count is reported rather than refused.
    identical_repeats: int


class BatchPlanResponse(BaseModel):
    """The compiled plan for a spec sheet. Read-only: no question is generated."""

    planned: list[PlannedQuestionOut]
    totals: BatchPlanTotals


class GenerateBatchResponse(BaseModel):
    """What a per-chunk run produced, and what it had planned to produce.

    ``created`` may be short of ``planned`` when the provider failed part-way: each
    question commits on its own, so a partial batch is a real outcome (ADR-032).
    """

    created: int
    question_ids: list[int]
    questions: list[QuestionSummary]
    planned: list[PlannedQuestionOut]


# ------------------------------------------------------------------------- feedback


class ReviewRequest(BaseModel):
    """A professor verdict.

    ``prompt`` / ``reference_solution`` / ``tests`` are only read for an ``edit``
    decision; the generated original is never overwritten (ADR-002).
    """

    decision: ReviewDecision
    reasons: list[RejectionReason] = Field(default_factory=list)
    comment: str | None = None
    prompt: str | None = None
    reference_solution: str | None = None
    tests: str | None = None
    #: An edit's figure (ADR-080), same kind as the question's; omitted leaves it as it is.
    #: Checked by the server, which answers with why it cannot be drawn.
    figure: dict[str, Any] | None = None
    professor_id: int | None = None
    #: The difficulty the professor says the question really is. Omitted by older clients;
    #: when present, the difficulty judge is at fault iff its verdict differs.
    corrected_difficulty: Difficulty | None = None
    #: The subtopic ids the professor says the question exercises. Omitted by older clients;
    #: when present it must name at least one subtopic.
    corrected_subtopic_ids: list[int] | None = Field(default=None, min_length=1)


class ReviewOutcomeOut(BaseModel):
    """What the system did with one review the moment it landed (ADR-037)."""

    cell: QuadrantCell
    judge: CalibrationLabel
    professor: CalibrationLabel
    #: The judges at fault. Empty means no single judge accounts for it.
    attributed_metrics: list[JudgeMetricId]
    attributed_labels: list[str]
    held_out: bool
    #: What the cell calls for, stated rather than left for the client to map.
    action: str
    #: Filled by the next round's lesson run (ADR-063), so always unset when the
    #: review is submitted.
    instruction_refreshed: bool = False
    refresh_error: str | None = None
    refresh_rule_count: int | None = None
    #: The judges relearned from this disagreement (ADR-039). Only the two
    #: disagreeing cells ever fill this.
    judges_refreshed: list[JudgeMetricId] = Field(default_factory=list)

    @classmethod
    def from_row(cls, row: ReviewOutcomeRow) -> ReviewOutcomeOut:
        metrics = list(row.attributed_metrics or [])
        return cls(
            cell=row.cell,
            judge=row.judge,
            professor=row.professor,
            attributed_metrics=metrics,
            attributed_labels=[metric.value.replace("_", " ") for metric in metrics],
            held_out=row.held_out,
            action=CELL_ACTIONS[row.cell],
            instruction_refreshed=row.instruction_refreshed,
            refresh_error=row.refresh_error,
            judges_refreshed=list(row.judges_refreshed or []),
        )


#: What each cell calls for, in the professor's terms. One sentence per cell,
#: published in the API so a client states the rule instead of reinventing it.
CELL_ACTIONS: dict[QuadrantCell, str] = {
    QuadrantCell.CONFIRMED_GOOD: (
        "Both accepted. Kept as evidence that would earn auto-acceptance for this type."
    ),
    QuadrantCell.MISSED: (
        "Two things went wrong: the generator wrote a question you would not keep, and the "
        "judge passed it. So this type's instruction and the named judge relearn next round. "
        "The only cell that makes auto-acceptance unsafe."
    ),
    QuadrantCell.FALSE_ALARM: (
        "The judge flagged a question you approved, so the named judge relearns next round. "
        "This costs review time, never a student."
    ),
    QuadrantCell.CONFIRMED_BAD: (
        "The judge was right and the question was not good enough. The generator is what "
        "to fix, so this type's instruction is relearned from your reviews next round."
    ),
}


class ReviewOut(BaseModel):
    """One immutable review record."""

    id: int
    question_id: int
    decision: ReviewDecision
    reasons: list[RejectionReason]
    reason_labels: list[str]
    comment: str | None
    changed_fields: list[str]
    professor_id: int | None
    reviewed_generator_name: str | None
    reviewed_generator_version: str | None
    generator_label: str
    created_at: datetime
    #: Absent when the question carried no completed judge evaluation, so there
    #: was no judge verdict for this review to agree or disagree with.
    outcome: ReviewOutcomeOut | None = None
    #: The professor's corrections, when the review carried any.
    corrected_difficulty: Difficulty | None = None
    corrected_subtopic_ids: list[int] | None = None

    @classmethod
    def from_row(cls, row: ProfessorReviewRow) -> ReviewOut:
        reasons = list(row.reasons or [])
        return cls(
            id=row.id,
            question_id=row.question_id,
            decision=row.decision,
            reasons=reasons,
            reason_labels=[REJECTION_REASON_LABELS[reason] for reason in reasons],
            comment=row.comment,
            changed_fields=list(row.changed_fields or []),
            professor_id=row.professor_id,
            reviewed_generator_name=row.reviewed_generator_name,
            reviewed_generator_version=row.reviewed_generator_version,
            generator_label=(
                f"{row.reviewed_generator_name}@{row.reviewed_generator_version}"
                if row.reviewed_generator_name
                else "unknown"
            ),
            created_at=row.created_at,
            corrected_difficulty=row.corrected_difficulty,
            corrected_subtopic_ids=(
                list(row.corrected_subtopic_ids) if row.corrected_subtopic_ids is not None else None
            ),
        )


class ReasonCount(BaseModel):
    code: RejectionReason
    label: str
    count: int


class ReviewStatsResponse(BaseModel):
    reviewed: int
    approved: int
    rejected: int
    edited: int
    reason_distribution: list[ReasonCount]


class ReviewListResponse(BaseModel):
    reviews: list[ReviewOut]
    total: int


# ----------------------------------------------------------------- judge prompts


class MetricFaultsOut(BaseModel):
    """How often one judge was at fault within one panel (ADR-041)."""

    metric: JudgeMetricId
    label: str
    missed: int
    false_alarms: int
    faults: int
    #: Faults per outcome, so panels of different sizes are comparable.
    fault_rate: float | None


class TrendPointOut(BaseModel):
    """One judge panel's agreement record."""

    rubric_version: str | None
    n: int
    first_seen: datetime | None
    last_seen: datetime | None
    confirmed_good: int
    missed: int
    false_alarm: int
    confirmed_bad: int
    agreement: float | None
    auto_accept_precision: float | None
    #: True while ``n`` is too small for the rates to describe the panel rather
    #: than whichever questions happened to be reviewed under it.
    small_sample: bool
    metrics: list[MetricFaultsOut]


class AgreementTrendResponse(BaseModel):
    """Agreement panel by panel, oldest first (ADR-041)."""

    points: list[TrendPointOut]
    total: int
    #: Whether the newest panel agrees more often than the oldest. A direction,
    #: never a significance claim: ``None`` until two panels have been measured.
    improved: bool | None
    min_panel_sample: int

    @classmethod
    def from_trend(cls, trend: AgreementTrend) -> AgreementTrendResponse:
        rates = {point.rubric_version: point.fault_rates for point in trend.points}
        return cls(
            points=[
                TrendPointOut(
                    rubric_version=point.rubric_version,
                    n=point.n,
                    first_seen=point.first_seen,
                    last_seen=point.last_seen,
                    confirmed_good=point.confirmed_good,
                    missed=point.missed,
                    false_alarm=point.false_alarm,
                    confirmed_bad=point.confirmed_bad,
                    agreement=point.agreement,
                    auto_accept_precision=point.auto_accept_precision,
                    small_sample=point.small_sample,
                    metrics=[
                        MetricFaultsOut(
                            metric=row.metric,
                            label=row.metric.value.replace("_", " "),
                            missed=row.missed,
                            false_alarms=row.false_alarms,
                            faults=row.faults,
                            fault_rate=rates[point.rubric_version][row.metric],
                        )
                        for row in point.metrics
                    ],
                )
                for point in trend.points
            ],
            total=trend.total,
            improved=trend.improved,
            min_panel_sample=MIN_PANEL_SAMPLE,
        )


class JudgePromptOut(BaseModel):
    """One metric judge's system prompt, shipped or professor-edited (ADR-038)."""

    metric: JudgeMetricId
    label: str
    #: The text this judge runs now.
    system_prompt: str
    #: The text it would run with no override, so the page can offer a revert
    #: and show what was changed away from.
    shipped_prompt: str
    edited: bool
    #: True when a model wrote the text, false when the professor typed it.
    learned: bool
    #: The rules learned from disagreements and rendered onto the shipped prompt.
    rules: list[str]
    #: How many disagreements the current rules came from.
    evidence_count: int
    #: Disagreements available to learn from now, which is how a stale judge is
    #: visible without re-reading the dataset.
    available_disagreements: int
    #: How often this judge has been rewritten. Informational: the rubric
    #: version, not this counter, is what identifies the panel.
    revision: int
    note: str | None
    updated_at: datetime | None


class JudgePromptListResponse(BaseModel):
    prompts: list[JudgePromptOut]
    #: The name the panel currently answers under. Every evaluation written from
    #: now on carries it, which is what lets calibration separate a repaired
    #: judge from the one it replaced.
    rubric_version: str
    shipped_rubric_version: str


class MetricTrustOut(BaseModel):
    observations: int
    agreements: int
    agreement_rate: float
    trusted: bool
    audit_revoked: bool
    #: Topic only: the reviews from this row's own Curriculum version (the window above pools
    #: the whole course). Trust needs ``min_topic_local`` of them.
    local_observations: int | None = None


class StyleTrustOut(BaseModel):
    """One (taxonomy, style) scope: whether its questions skip review, and why not."""

    curriculum_version_id: int
    style_id: str
    style_name: str | None
    trusted: bool
    #: ``difficulty``, ``subtopic``, ``acceptance`` and ``custom:<id>`` windows.
    metrics: dict[str, MetricTrustOut]


class JudgeStatsOut(BaseModel):
    """Step 13: how often the professor agreed with one judge, pooled over styles' windows."""

    metric: JudgeMetricId
    observations: int
    agreements: int
    agreement_rate: float | None


class JudgeStatsResponse(BaseModel):
    rubric_version: str
    judges: list[JudgeStatsOut]
    styles: list[StyleTrustOut]
    held_out_pairs: int
    held_out_needed: int
    learning_enabled: bool
    #: True while any style of this subject is trusted; the judges' round learning waits.
    learning_paused: bool
    trusted_style_count: int
    min_observations: int
    min_agreement: float
    min_acceptance: float
    min_topic_local: int


class JudgeScorecardOut(BaseModel):
    """One judge on ``GET /api/judges/scorecard`` (ADR-064, m8)."""

    metric: JudgeMetricId
    n: int
    agreements: int
    agreement: float | None
    kappa: float | None
    agreement_low: float | None
    agreement_high: float | None
    missed: int
    false_alarms: int
    flags: int
    flag_rate: float | None
    retries: int
    drops: int


class JudgeScorecardResponse(BaseModel):
    """Per-judge agreement, κ, Wilson 95% range, and round retries/drops."""

    judges: list[JudgeScorecardOut]

    @classmethod
    def from_report(cls, report: JudgeScorecardReport) -> JudgeScorecardResponse:
        return cls(
            judges=[JudgeScorecardOut.model_validate(row.model_dump()) for row in report.judges]
        )


class JudgePromptRequest(BaseModel):
    """A professor's replacement text for one judge."""

    system_prompt: str = Field(min_length=1)
    note: str | None = None

    @field_validator("system_prompt")
    @classmethod
    def _must_say_something(cls, value: str) -> str:
        """Refuse whitespace. A blank prompt would silently disable a judge.

        ``min_length`` alone accepts "   ", which the route then strips to
        nothing -- and a judge asked to answer with no instruction returns
        whatever it likes while still reporting a verdict.
        """
        stripped = value.strip()
        if not stripped:
            raise ValueError("A judge prompt must not be blank.")
        return stripped


class JudgePromptSaveResponse(BaseModel):
    prompt: JudgePromptOut
    rubric_version: str
    #: True when the save changed the panel's identity, which is the normal case.
    #: False means the submitted text equals what was already in force.
    rubric_version_changed: bool


class JudgePromptRefreshResponse(BaseModel):
    """What one learned judge repair did (ADR-039)."""

    prompt: JudgePromptOut
    rubric_version: str
    rubric_version_changed: bool
    #: False when no attributable disagreement exists yet, so nothing was learned
    #: and the prompt is unchanged.
    learned: bool
    rule_count: int
    evidence_count: int


# ------------------------------------------------------------- type instructions


class TypeInstructionOut(BaseModel):
    """What the generator is told for one question type (ADR-033, ADR-063).

    ``instruction`` is the shipped text plus the type's **active** guidelines, ``rules`` their
    texts, and ``learned`` whether there is any. ``review_count`` is the distinct reviews
    behind them; ``available_reviews`` how many reviews of the type exist.
    """

    question_type: QuestionType
    instruction: str
    rules: list[str]
    learned: bool
    review_count: int
    available_reviews: int
    updated_at: datetime | None


class TypeInstructionListResponse(BaseModel):
    instructions: list[TypeInstructionOut]


class GuidelineOut(BaseModel):
    """One learned guideline (ADR-063): pending until two reviews or a confirm, then sent."""

    id: int
    #: ``generator:<question type>`` (``judge:<metric>`` from m11).
    target: str
    #: The question type of a generator guideline, else ``None``.
    question_type: QuestionType | None
    text: str
    status: GuidelineStatus
    #: Distinct reviews supporting it; two make it active.
    support_count: int
    review_ids: list[int]
    confirmed_by_professor: bool
    created_at: datetime
    updated_at: datetime | None

    @classmethod
    def from_row(cls, row: MemoryGuidelineRow) -> GuidelineOut:
        kind, _, name = row.target.partition(":")
        question_type = (
            QuestionType(name)
            if kind == "generator" and name in {item.value for item in QuestionType}
            else None
        )
        review_ids = list(dict.fromkeys(row.review_ids or []))
        return cls(
            id=row.id,
            target=row.target,
            question_type=question_type,
            text=row.text,
            status=row.status,
            support_count=len(review_ids),
            review_ids=review_ids,
            confirmed_by_professor=row.confirmed_by_professor,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )


class GuidelineListResponse(BaseModel):
    """``GET /api/guidelines``: the course subject's pending and active guidelines."""

    #: Distinct supporting reviews that make a guideline active without a confirm.
    active_support: int
    guidelines: list[GuidelineOut]


# ---------------------------------------------------------------------- calibration


class CalibrationResultsResponse(BaseModel):
    """How often the advisory judge agreed with the professor (ADR-029).

    Every rate is ``null`` when its denominator is zero, so a client can tell
    "no data yet" from "agreed with nothing". ``n`` counts questions, not
    reviews, and ``judge_accept_count`` is published so a rate resting on two
    questions is not read as a property of the judge.
    """

    n: int
    judge_accept_count: int
    agreement: float | None
    auto_accept_precision: float | None
    unsafe_auto_accept_rate: float | None
    #: The same pairs split four ways. ``missed`` is the only cell that makes
    #: auto-acceptance unsafe, so it is published beside the rate that hides
    #: it inside a denominator (ADR-034).
    quadrant: QuadrantCounts
    #: Every judge version behind these figures. More than one entry means the
    #: report describes two judges and cannot be read as a property of either.
    rubric_versions: list[str]
    #: Agreement per metric, and the two confusion tables. Present because the
    #: judge and the professor now share one vocabulary, so "how often did the
    #: subtopic reviewer agree" is answerable rather than inferred (ADR-031).
    metrics: list[MetricAgreement]
    subtopic_confusions: list[SubtopicConfusion]
    difficulty_confusions: list[DifficultyConfusion]

    @classmethod
    def from_report(cls, report: CalibrationReport) -> CalibrationResultsResponse:
        return cls(
            n=report.n,
            judge_accept_count=report.judge_accept_count,
            agreement=report.agreement,
            auto_accept_precision=report.auto_accept_precision,
            unsafe_auto_accept_rate=report.unsafe_auto_accept_rate,
            quadrant=report.quadrant,
            rubric_versions=report.rubric_versions,
            metrics=report.metrics,
            subtopic_confusions=report.subtopic_confusions,
            difficulty_confusions=report.difficulty_confusions,
        )


class CalibrationPairOut(BaseModel):
    """One counted question: what the judge said, what the professor said.

    The evidence behind the rates, kept out of ``CalibrationResultsResponse`` so
    that response stays the fixed five-figure summary. Questions excluded from
    the measurement do not appear here at all.
    """

    question_id: int
    judge: CalibrationLabel
    professor: CalibrationLabel
    agrees: bool
    #: Which of the four outcomes this pair is (ADR-034).
    cell: QuadrantCell
    question_type: QuestionType | None
    rubric_version: str | None
    #: Reserved for scoring a repaired judge, so absent from the repair lists
    #: (ADR-035).
    held_out: bool
    #: The judges that passed this question while the professor objected, and
    #: those that failed it while the professor did not. Empty when no single
    #: judge can be held responsible -- which is the honest answer, not a
    #: reason to name the nearest one.
    missed_metrics: list[JudgeMetricId]
    false_alarm_metrics: list[JudgeMetricId]

    @classmethod
    def from_pair(cls, pair: CalibrationPair) -> CalibrationPairOut:
        return cls(
            question_id=pair.question_id,
            judge=pair.judge,
            professor=pair.professor,
            agrees=pair.agrees,
            cell=pair.cell,
            question_type=pair.question_type,
            rubric_version=pair.rubric_version,
            held_out=pair.held_out,
            missed_metrics=pair.missed_metrics,
            false_alarm_metrics=pair.false_alarm_metrics,
        )


class CalibrationPairsResponse(BaseModel):
    pairs: list[CalibrationPairOut]
    total: int


class TypeCalibrationOut(BaseModel):
    """One question type's four-cell report (ADR-034).

    The type is the unit a professor would authorise, because the instruction
    the generator follows is per type (ADR-033). A pooled figure describes a
    mixture of generators and authorises none of them.
    """

    question_type: QuestionType | None
    report: CalibrationResultsResponse
    #: The same arithmetic over held-out pairs only (ADR-035): what a repaired
    #: judge is scored on, as opposed to what a repair is allowed to read.
    check_report: CalibrationResultsResponse
    pairs: list[CalibrationPairOut]

    @classmethod
    def from_type_calibration(cls, calibration: TypeCalibration) -> TypeCalibrationOut:
        return cls(
            question_type=calibration.question_type,
            report=CalibrationResultsResponse.from_report(calibration.report),
            check_report=CalibrationResultsResponse.from_report(calibration.check_report),
            pairs=[CalibrationPairOut.from_pair(pair) for pair in calibration.pairs],
        )


class CalibrationQuadrantResponse(BaseModel):
    """The four-cell breakdown, whole-corpus and per question type."""

    overall: CalibrationResultsResponse
    types: list[TypeCalibrationOut]
    #: Judges whose fault can never be attributed, because the professor's
    #: vocabulary has no reason that contradicts them. Stated rather than
    #: silently omitted.
    unattributable_metrics: list[JudgeMetricId]
    #: One question in this many is held out. Published so a client can state
    #: the rule rather than infer it from which ids happen to be flagged.
    held_out_divisor: int


# ------------------------------------------------------------------ evaluation


class EvaluationHistoryEntry(BaseModel):
    """One retained evaluation of a question (ADR-030).

    ``evaluation`` is the stored blob rather than a parsed
    :class:`PedagogicalEvaluation`, because history includes rows written under
    an older rubric that may no longer validate. Dropping them would be losing
    the record this table exists to keep, so the summary columns beside it are
    what a client should read first.
    """

    id: int
    question_id: int
    run_id: str
    trigger: EvaluationTrigger
    created_at: datetime
    judge_model: str | None
    rubric_version: str | None
    eval_status: str | None
    gate: str | None
    #: How many of the four metrics passed, when the blob is readable. ``None``
    #: for a skipped judgement or one written under a superseded rubric.
    passed_metrics: int | None
    is_current: bool
    evaluation: dict[str, Any] | None

    @classmethod
    def from_row(cls, row: QuestionEvaluationRow, *, is_current: bool) -> EvaluationHistoryEntry:
        metrics = (row.evaluation or {}).get("metrics")
        passed = None
        if isinstance(metrics, list):
            passed = sum(
                1 for metric in metrics if isinstance(metric, dict) and metric.get("passed") is True
            )
        return cls(
            id=row.id,
            question_id=row.question_id,
            run_id=row.run_id,
            trigger=row.trigger,
            created_at=row.created_at,
            judge_model=row.judge_model,
            rubric_version=row.rubric_version,
            eval_status=row.eval_status,
            gate=row.gate,
            passed_metrics=passed,
            is_current=is_current,
            evaluation=row.evaluation,
        )


class EvaluationHistoryResponse(BaseModel):
    """A question's judge history, newest first."""

    question_id: int
    evaluations: list[EvaluationHistoryEntry]
    total: int


class JudgeBatchRunOut(BaseModel):
    """One bulk re-run, as a professor needs to see it.

    ``provider_batch_ids`` is a list because a bank larger than the per-job cap
    is split into several provider jobs that share this one run id.
    """

    run_id: str
    status: JudgeBatchStatus
    model: str
    rubric_version: str
    provider_batch_ids: list[str]
    question_count: int
    completed_count: int
    failed_count: int
    submitted_at: datetime | None
    completed_at: datetime | None
    error_detail: str | None

    @classmethod
    def from_row(cls, row: JudgeBatchRunRow) -> JudgeBatchRunOut:
        return cls(
            run_id=row.run_id,
            status=row.status,
            model=row.model,
            rubric_version=row.rubric_version,
            provider_batch_ids=list(row.provider_batch_ids or []),
            question_count=row.question_count,
            completed_count=row.completed_count,
            failed_count=row.failed_count,
            submitted_at=row.submitted_at,
            completed_at=row.completed_at,
            error_detail=row.error_detail,
        )


class SubmitBatchRunRequest(BaseModel):
    """Optional narrowing of a re-run to named questions.

    Omitted means the whole eligible bank. Ineligible ids are dropped rather
    than rejected: the eligibility rule is ADR-024's, not the caller's to waive.
    """

    question_ids: list[int] | None = None


class SubmitBatchRunResponse(BaseModel):
    """What a submission did, including the one-off backfill it may have run."""

    run: JudgeBatchRunOut
    submitted: int
    skipped: int
    backfilled: int

    @classmethod
    def from_result(cls, result: SubmissionResult) -> SubmitBatchRunResponse:
        return cls(
            run=JudgeBatchRunOut.from_row(result.run),
            submitted=result.submitted,
            skipped=result.skipped,
            backfilled=result.backfilled,
        )


class BatchRunListResponse(BaseModel):
    runs: list[JudgeBatchRunOut]
    total: int


class PollBatchRunResponse(BaseModel):
    """What one poll collected.

    ``already_recorded`` is published so that re-polling a finished run reads as
    "nothing new" rather than as a run that produced nothing.
    """

    run: JudgeBatchRunOut
    status: JudgeBatchStatus
    ingested: int
    failed: int
    already_recorded: int

    @classmethod
    def from_result(cls, result: IngestResult) -> PollBatchRunResponse:
        return cls(
            run=JudgeBatchRunOut.from_row(result.run),
            status=result.status,
            ingested=result.ingested,
            failed=result.failed,
            already_recorded=result.already_recorded,
        )


# -------------------------------------------------------------------- coverage


class CoverageReportResponse(BaseModel):
    """The subtopic x difficulty grid, and what it means (ADR-036).

    ``empty_cells`` and ``thin_cells`` stay separate: an empty cell is a request
    the adaptive engine cannot satisfy, a thin one is satisfied repetitively.
    ``is_servable`` is the blocking condition; ``is_ready`` is the comfortable
    one.
    """

    curriculum_version_id: int | None
    curriculum_label: str | None
    set_version_id: int | None
    minimum_per_cell: int
    question_count: int
    total_cells: int
    empty_cells: int
    thin_cells: int
    ready_cells: int
    #: Cells still owed questions, empty and thin alike. The unit the page
    #: counts in, because one question can close a gap in three rows at once.
    gap_count: int
    #: Sum of the per-cell shortfalls. An upper bound on the questions to write.
    questions_needed: int
    is_servable: bool
    is_ready: bool
    #: The rows grouped as the professor reads them, in taxonomy order.
    topics: list[TopicCoverage]
    #: The same rows, flat. Kept because a client asking "which subtopics are
    #: short" should not have to walk a tree to find out.
    subtopics: list[SubtopicCoverage]
    #: Topics with a generation run in flight right now, on this server process
    #: (not persisted -- a restart mid-run means the run is actually gone too).
    #: Lets the Generate button rehydrate its "generating" state after a reload
    #: or navigating away and back, instead of forgetting a run is still going
    #: and inviting a second one over the same gaps.
    active_run_topic_ids: list[int] = Field(default_factory=list)

    @classmethod
    def from_report(
        cls,
        report: CoverageReport,
        *,
        active_run_topic_ids: Sequence[int] = (),
    ) -> CoverageReportResponse:
        return cls(
            curriculum_version_id=report.curriculum_version_id,
            curriculum_label=report.curriculum_label,
            set_version_id=report.set_version_id,
            minimum_per_cell=report.minimum_per_cell,
            question_count=report.question_count,
            total_cells=report.total_cells,
            empty_cells=report.empty_cells,
            thin_cells=report.thin_cells,
            ready_cells=report.ready_cells,
            gap_count=report.gap_count,
            questions_needed=report.questions_needed,
            is_servable=report.is_servable,
            is_ready=report.is_ready,
            topics=report.topics,
            subtopics=report.subtopics,
            active_run_topic_ids=list(active_run_topic_ids),
        )


class CoverageTargetRef(BaseModel):
    """One cell a professor asked to have filled."""

    subtopic_id: int
    difficulty: Difficulty


class GeneratedRunQuestion(BaseModel):
    """One question a generation run produced, and how its aim landed.

    ``requested_subtopic_id`` is the gap the professor picked; ``claimed_*`` is
    what the generator classified the question as after reading the chunk
    (ADR-031). ``aim_matched`` is the two agreeing at the topic level -- reported,
    never used to filter, so a drift is visible in the review queue instead.
    """

    question_id: int
    requested_subtopic_id: int
    requested_difficulty: Difficulty
    claimed_topic_id: int | None
    claimed_subtopic_ids: list[int]
    chunk_id: str
    status: QuestionStatus
    aim_matched: bool


class SkippedRunTarget(BaseModel):
    """A gap target the run did not generate for, and why."""

    subtopic_id: int
    difficulty: Difficulty
    reason: str


class FailedRunTarget(BaseModel):
    """A gap target whose generation call reached the provider and failed.

    The chunk was retrieved and the request was well formed; the model call
    itself did not return a usable question. What the run already produced is
    kept (ADR-032), so this is reported beside ``generated`` rather than raised.
    """

    subtopic_id: int
    difficulty: Difficulty
    chunk_id: str
    error: str


class GenerationRunResponse(BaseModel):
    """The outcome of one coverage "Generate" run.

    Always 200, even when ``failed`` is non-empty: a run that produced some
    questions and lost others part-way is a real, reportable outcome, not an
    error to swallow the successes for.
    """

    run_id: str
    generated: list[GeneratedRunQuestion]
    skipped: list[SkippedRunTarget]
    failed: list[FailedRunTarget]
    possible_duplicates: int


class TaxonomyLinkOut(BaseModel):
    """One taxonomy and the classroom link it has, if any (ADR-053)."""

    curriculum_version_id: int
    label: str
    #: Approved questions it has now -- what creating or updating the link would freeze.
    approved_question_count: int
    #: The snapshot its link serves; ``None`` until the link is created.
    classroom: QuestionSetOut | None


class TaxonomyLinkListResponse(BaseModel):
    links: list[TaxonomyLinkOut]


class QuestionSetOut(BaseModel):
    """One frozen set of approved questions.

    ``question_count`` is what was frozen; ``member_count`` is what is still
    there. They differ only if a member question was deleted, and publishing
    both is what makes that visible rather than silently rewriting the set's
    size.
    """

    id: int
    label: str
    notes: str | None
    curriculum_version_id: int | None
    question_count: int
    member_count: int
    created_at: datetime
    question_ids: list[int]
    is_prod: bool = False

    @classmethod
    def from_row(cls, row: QuestionSetVersionRow, *, is_prod: bool = False) -> QuestionSetOut:
        return cls(
            id=row.id,
            label=row.label,
            notes=row.notes,
            curriculum_version_id=row.curriculum_version_id,
            question_count=row.question_count,
            member_count=len(row.members),
            created_at=row.created_at,
            question_ids=[member.question_id for member in row.members],
            is_prod=is_prod,
        )


class QuestionSetListResponse(BaseModel):
    sets: list[QuestionSetOut]
    total: int


class CreateQuestionSetRequest(BaseModel):
    """Freeze the currently approved questions under a name."""

    label: str = Field(min_length=1, max_length=200)
    notes: str | None = None


# -------------------------------------------------------------------- students


class StudentOut(BaseModel):
    """One learner. No credentials: there is no authentication (ADR-041)."""

    id: int
    display_name: str
    email: str
    created_at: datetime
    answered_count: int = 0

    @classmethod
    def from_row(cls, row: StudentRow, *, answered_count: int = 0) -> StudentOut:
        return cls(
            id=row.id,
            display_name=row.display_name,
            email=row.email,
            created_at=row.created_at,
            answered_count=answered_count,
        )


class StudentRosterRowOut(BaseModel):
    """One learner as the roster table shows them.

    Carries the attempt aggregates the roster used to derive on the client from
    a per-student progress fetch: the average, the answered count, when they were
    last active, and the running-average series the row sparkline draws.
    """

    id: int
    display_name: str
    email: str
    created_at: datetime
    answered_count: int = 0
    average_score: float | None = None
    last_activity_at: datetime | None = None
    score_series: list[float] = Field(default_factory=list)


class StudentListResponse(BaseModel):
    """A page of the roster. ``total`` counts the learners matching the filters,
    not the page, so the client can render page controls."""

    students: list[StudentRosterRowOut]
    total: int
    page: int = 1
    page_size: int = 20


class ClassTrendAttemptOut(BaseModel):
    """One scored answer, cohort-wide, for the class trend graph."""

    student_id: int
    score: float
    answered_at: datetime | None = None
    created_at: datetime
    ordinal: int


class ClassWeaknessStudentOut(BaseModel):
    id: int
    name: str
    weakness: float
    answered: int


class ClassWeaknessCellOut(BaseModel):
    subtopic_id: int
    subtopic_name: str
    topic_name: str
    average_weakness: float
    student_count: int
    affected: list[ClassWeaknessStudentOut] = Field(default_factory=list)


class ClassSummaryOut(BaseModel):
    """Cohort-wide numbers the roster's aggregate cards need, computed over every
    learner regardless of which roster page is open."""

    student_count: int
    measured_students: int
    average_score: float | None = None
    scored_attempts: list[ClassTrendAttemptOut] = Field(default_factory=list)
    weakness_cells: list[ClassWeaknessCellOut] = Field(default_factory=list)


class StudentIdentityOut(BaseModel):
    """A learner plus the token their browser keeps to come back as them.

    Returned only from enrolment and resume -- the two calls a student's own
    browser makes. The professor-facing :class:`StudentOut` never carries the
    token.
    """

    id: int
    display_name: str
    email: str
    created_at: datetime
    resume_token: str

    @classmethod
    def from_row(cls, row: StudentRow) -> StudentIdentityOut:
        return cls(
            id=row.id,
            display_name=row.display_name,
            email=row.email,
            created_at=row.created_at,
            resume_token=row.resume_token,
        )


class CreateStudentRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=200)
    email: EmailStr


class ResumeStudentRequest(BaseModel):
    """A returning browser identifying itself against one classroom link."""

    resume_token: str = Field(min_length=1, max_length=64)
    set_version_id: int


class TrainingSessionOut(BaseModel):
    """One run against one frozen question set (ADR-036)."""

    id: int
    student_id: int
    student_name: str | None
    set_version_id: int | None
    set_label: str | None
    rng_seed: int
    created_at: datetime
    ended_at: datetime | None
    served_count: int
    answered_count: int
    #: A focused run's topic (ADR-085); ``None`` in auto mode.
    focus_topic_id: int | None = None
    focus_topic_name: str | None = None
    #: How many questions a focused run serves before it ends; ``None`` in auto mode.
    question_limit: int | None = None

    @classmethod
    def from_row(
        cls,
        row: TrainingSessionRow,
        *,
        student_name: str | None = None,
        set_label: str | None = None,
        focus_topic_name: str | None = None,
    ) -> TrainingSessionOut:
        attempts = list(row.attempts)
        return cls(
            focus_topic_id=row.focus_topic_id,
            focus_topic_name=focus_topic_name,
            question_limit=row.question_limit,
            id=row.id,
            student_id=row.student_id,
            student_name=student_name,
            set_version_id=row.set_version_id,
            set_label=set_label,
            rng_seed=row.rng_seed,
            created_at=row.created_at,
            ended_at=row.ended_at,
            served_count=len(attempts),
            answered_count=sum(1 for attempt in attempts if attempt.score is not None),
        )


class StudentResumeOut(BaseModel):
    """Who a resume token belongs to, and the run to drop them back into if any."""

    student: StudentIdentityOut
    active_session: TrainingSessionOut | None


class TrainingSessionListResponse(BaseModel):
    sessions: list[TrainingSessionOut]
    total: int


class StartTrainingSessionRequest(BaseModel):
    student_id: int
    set_version_id: int
    #: Learn one topic (ADR-085): a focused adaptive run of a few questions. Omit for auto mode.
    focus_topic_id: int | None = None


class ClassroomTopicOut(BaseModel):
    """One topic a learner can Learn; subtopics stay internal to the engine (ADR-085)."""

    id: int
    name: str
    #: Approved questions the set can serve for the topic now.
    question_count: int
    #: Whether Learn can start: questions in the bank, or a classroom that writes them live.
    available: bool
    #: The learner's BKT mastery of the topic (0-1), when the request names a learner.
    mastery: float | None = None


class ClassroomSyllabusOut(BaseModel):
    """A classroom's topics, for Learn on one topic (ADR-085)."""

    set_version_id: int
    question_limit: int
    topics: list[ClassroomTopicOut]


#: A stimulus as a student sees it (ADR-086): the validated model's display fields only, a
#: union discriminated by ``kind``. Stimuli hold no answer key by contract.
StimulusOut = Stimulus


class ParsonsBlockOut(BaseModel):
    """One draggable block, including the indentation it should display with."""

    id: str
    text: str
    indent: int = Field(ge=0)


class StudentTutorialBlockOut(BaseModel):
    """A tutorial block as a student sees it: what to draw, nothing about how it was made."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    recipe_id: str
    guidance_level: GuidanceLevel
    renderer: TutorialRenderer
    payload: dict[str, Any]


class ServedQuestionOut(BaseModel):
    """One question as the student sees it.

    Every presentable field is listed explicitly. The stored ``content`` is never
    published as-is, because it holds the answer -- ``correct_option_index``,
    ``correct_answer``, ``expected``, ``correct_order``, ``reference_solution`` and the
    rest all live there. The fields come from one whitelist
    (:func:`app.assessment.serving.student_payload`), shared with static quizzes, so adding a
    blueprint or a response cannot leak its answer by default.
    """

    training_session_id: int
    attempt_id: int
    ordinal: int
    #: True when this was already outstanding rather than freshly drawn.
    resumed: bool
    #: True when the requested difficulty was unavailable (ADR-041).
    fallback_used: bool
    #: True when the question was generated on demand for this student.
    live: bool = False
    requested_difficulty: Difficulty
    served_difficulty: Difficulty
    subtopic_id: int | None
    subtopic_name: str | None
    question_id: int
    question_type: QuestionType | None
    #: The registered blueprint (ADR-086); ``None`` for a question written before blueprints.
    blueprint_id: str | None = None
    #: How the student answers: the widget to show. Set for blueprint and legacy questions.
    response_type: ResponseKind | None = None
    prompt: str
    #: What the student reads alongside the prompt (code, diagram, chart, table, SVG).
    stimulus: StimulusOut | None = None
    #: Choice responses (multiple choice, select-all, true/false).
    options: list[str] | None = None
    #: Select-all: the student may pick several options (submitted as ``"0,2"``).
    multi_select: bool = False
    #: Legacy output prediction, code completion and debugging: the code to reason about.
    code: str | None = None
    #: Ordering only, in a shuffled order the student has to fix.
    blocks: list[ParsonsBlockOut] | None = None
    #: Ordering only: whether the student sets each block's indent.
    allow_indent: bool = True
    #: Code editor only: what the editor starts with, and its language.
    starter_code: str | None = None
    code_language: str | None = None
    #: How to write the answer, for types that need it (e.g. "a number with its unit").
    answer_hint: str | None = None
    #: The figure to read before answering (ADR-080), legacy questions.
    figure: Figure | None = None
    #: Numeric response only: whether the answer takes a unit. ``None`` for other types.
    takes_unit: bool | None = None
    #: Read before answering: the first question of a topic whose prior mastery is low
    #: (Phase 6). Empty otherwise.
    preteach_blocks: list[StudentTutorialBlockOut] = Field(default_factory=list)

    @classmethod
    def from_served(cls, served: Any, *, subtopic_name: str | None = None) -> ServedQuestionOut:
        from app.assessment.serving import student_payload

        attempt = served.attempt
        question = served.question
        blueprint_id = getattr(question, "blueprint_id", None)
        view = student_payload(
            blueprint_id=blueprint_id,
            question_type=question.question_type,
            content=question.content,
            seed=attempt.id,
        )
        return cls(
            training_session_id=attempt.session_id,
            attempt_id=attempt.id,
            ordinal=attempt.ordinal,
            resumed=served.resumed,
            fallback_used=served.fallback_used,
            live=getattr(served, "live", False),
            requested_difficulty=attempt.requested_difficulty,
            served_difficulty=attempt.served_difficulty,
            subtopic_id=attempt.subtopic_id,
            subtopic_name=subtopic_name,
            question_id=question.id,
            question_type=question.question_type,
            blueprint_id=blueprint_id,
            response_type=view.response_type,
            prompt=question.prompt,
            stimulus=view.stimulus,
            options=view.options,
            multi_select=view.multi_select,
            code=view.code,
            blocks=None
            if view.blocks is None
            else [ParsonsBlockOut(**block) for block in view.blocks],
            allow_indent=view.allow_indent,
            starter_code=view.starter_code,
            code_language=view.code_language,
            answer_hint=view.answer_hint,
            figure=view.figure,
            takes_unit=view.takes_unit,
        )


class AnswerRequest(BaseModel):
    answer: str = ""


class AnsweredOut(BaseModel):
    """What one submitted answer was worth, and what it moved."""

    training_session_id: int
    attempt_id: int
    question_id: int
    score: float
    passed_tests: int | None
    total_tests: int | None
    #: Failing-test evidence, or the author's explanation for a discrete question.
    detail: str | None
    mastery_before: float | None
    mastery_after: float | None
    #: Composed from the run's frozen tutorial blocks (Phase 6): worked after a wrong answer,
    #: fading as mastery rises. Empty when the set has none; the card keeps ``detail``.
    tutorial_blocks: list[StudentTutorialBlockOut] = Field(default_factory=list)

    @classmethod
    def from_result(cls, result: Any) -> AnsweredOut:
        attempt = result.attempt
        return cls(
            training_session_id=attempt.session_id,
            attempt_id=attempt.id,
            question_id=attempt.question_id,
            score=result.scored.score,
            passed_tests=result.scored.passed_tests,
            total_tests=result.scored.total_tests,
            detail=result.scored.detail,
            mastery_before=result.mastery_before,
            mastery_after=result.mastery_after,
        )


class TopicMasteryOut(BaseModel):
    """One topic's BKT state, and the difficulty it currently implies."""

    topic_id: int
    topic_name: str
    p_known: float
    band: MasteryBand
    next_difficulty: Difficulty
    observations: int


class SubtopicWeaknessOut(BaseModel):
    """One subtopic's weakness -- its weight in the roulette."""

    subtopic_id: int
    subtopic_name: str
    topic_name: str
    weakness: float
    observations: int


class AttemptOut(BaseModel):
    """One question served to a student, answered or not."""

    id: int
    session_id: int
    ordinal: int
    question_id: int
    question_type: QuestionType | None
    subtopic_id: int | None
    requested_difficulty: Difficulty
    served_difficulty: Difficulty
    score: float | None
    passed_tests: int | None
    total_tests: int | None
    #: What the student submitted, verbatim -- an option index for a discrete
    #: type, source code for an executable one. ``None`` while the attempt is
    #: still open. Lets a past-question review show the learner's own choice
    #: beside the correct answer.
    answer: str | None
    created_at: datetime
    answered_at: datetime | None
    #: The topic's mastery just before and after this answer; ``None`` while open. Lets a
    #: finished run report where it started and ended, whatever later runs did since.
    mastery_before: float | None = None
    mastery_after: float | None = None

    @classmethod
    def from_row(cls, row: StudentAttemptRow) -> AttemptOut:
        return cls(
            id=row.id,
            session_id=row.session_id,
            ordinal=row.ordinal,
            question_id=row.question_id,
            question_type=row.question.question_type if row.question else None,
            subtopic_id=row.subtopic_id,
            requested_difficulty=row.requested_difficulty,
            served_difficulty=row.served_difficulty,
            score=row.score,
            passed_tests=row.passed_tests,
            total_tests=row.total_tests,
            answer=row.answer,
            created_at=row.created_at,
            answered_at=row.answered_at,
            mastery_before=row.mastery_before,
            mastery_after=row.mastery_after,
        )


class StudentProgressOut(BaseModel):
    """Everything measured about one learner.

    ``topics`` and ``subtopics`` list only what has actually been scored. State
    rows are created on first touch (ADR-041), so an untouched subtopic has no
    row and appears here as nothing rather than as a fabricated starting value.
    """

    student: StudentOut
    answered: int
    average_score: float | None
    topics: list[TopicMasteryOut]
    subtopics: list[SubtopicWeaknessOut]
    recent_attempts: list[AttemptOut]
    sessions: list[TrainingSessionOut]


class ChunkSummary(BaseModel):
    """One chunk's identity and location, without its text."""

    id: str
    book_id: int
    ordinal: int
    page_start: int | None
    page_end: int | None
    heading_path: list[str]
    label: str
    location_label: str | None
    char_count: int

    @classmethod
    def from_chunk(cls, chunk: Chunk) -> ChunkSummary:
        return cls(
            id=chunk.id,
            book_id=chunk.book_id,
            ordinal=chunk.ordinal,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            heading_path=chunk.heading_path,
            label=chunk.label,
            location_label=chunk.location_label,
            char_count=len(chunk.text),
        )


class ChunkOut(BaseModel):
    """One chunk of a book version, with the citation that makes it traceable."""

    id: str
    book_id: int
    book_version: int
    ordinal: int
    page_start: int | None
    page_end: int | None
    heading_path: list[str]
    citation: str
    text: str

    @classmethod
    def from_chunk(cls, chunk: Chunk) -> ChunkOut:
        return cls(
            id=chunk.id,
            book_id=chunk.book_id,
            book_version=chunk.book_version,
            ordinal=chunk.ordinal,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            heading_path=chunk.heading_path,
            citation=chunk.citation(),
            text=chunk.text,
        )


class ChunkListResponse(BaseModel):
    chunks: list[ChunkOut]
    total: int


class ChunkOutlineEntry(BaseModel):
    """One chunk without its text, and how many questions it has already produced."""

    chunk: ChunkSummary
    #: Re-generating is allowed; the count is here so it is a decision, not an accident.
    existing_question_count: int


class ChunkOutlineResponse(BaseModel):
    """``GET /chunks/outline``: a book's current chunks in reading order, for a chunk picker."""

    book: BookSummary
    chunks: list[ChunkOutlineEntry]


class RetrievedChunkOut(BaseModel):
    """One chunk returned by semantic retrieval."""

    chunk_id: str
    book_id: int
    book_title: str
    heading_path: list[str]
    page_start: int | None
    page_end: int | None
    score: float
    snippet: str

    @classmethod
    def from_result(cls, result: RetrievedChunk) -> RetrievedChunkOut:
        return cls(**result.__dict__)


class StyleListResponse(BaseModel):
    """``GET /api/styles``: one subject's style library, then the course's own styles."""

    subject: str
    styles: list[QuestionStyle]
    #: Which of ``styles`` belong to this course only (the rest ship with the library).
    course_style_ids: list[str] = Field(default_factory=list)


class CreateCourseStyleRequest(BaseModel):
    """``POST /api/styles``: one style in the library's YAML format (CONTRIBUTING-styles.md)."""

    yaml: str = Field(min_length=1, max_length=50_000)


class SuggestSetupRequest(BaseModel):
    """``POST /api/setup/suggest``."""

    curriculum_version_id: int


#: ``POST /api/setup/suggest`` returns the suggester's own model unchanged.
SetupSuggestionResponse = SetupSuggestion


class SubtopicStyles(BaseModel):
    """The styles approved for one subtopic."""

    subtopic_id: int
    style_ids: list[str]


class SaveSetupRequest(BaseModel):
    """``POST /api/setup``: the professor's approved setup.

    ``cell_targets`` is the suggester's, passed back unchanged -- the professor does not edit
    counts. A subtopic with no approved styles is simply absent from ``approved_styles``.
    """

    curriculum_version_id: int
    approved_styles: list[SubtopicStyles]
    cell_targets: list[CellTarget]
    round_size: int = Field(default=10, ge=1, le=50)
    #: False saves the setup without starting a round (no model credit spent).
    generate: bool = True


class SaveSetupResponse(BaseModel):
    """The saved setup and the round it started, if any."""

    setup_id: int
    round_id: int | None = None


class GenerationRoundOut(BaseModel):
    """``GET /api/rounds/{id}``: one round's status and progress."""

    id: int
    setup_id: int
    number: int
    status: RoundStatus
    requested: int
    produced: int
    dropped: int
    skipped: int = 0
    skip_reason: str | None = None
    #: Reviews the round learned from before generating, and why some were not (ADR-063).
    lessons_applied: int = 0
    lessons_error: str | None = None
    #: What the drift check saw in the round's questions, if anything looked off (ADR-063).
    drift_warning: str | None = None
    #: Targets whose first attempt passed, out of ``produced + dropped``; ``None`` for rounds
    #: generated before it was counted (m6).
    first_attempt_passed: int | None = None
    #: Cells not generated because every facet of their subtopic is covered (m7).
    saturated: str | None = None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None

    @classmethod
    def from_row(cls, row: GenerationRoundRow) -> GenerationRoundOut:
        return cls(
            id=row.id,
            setup_id=row.setup_id,
            number=row.number,
            status=row.status,
            requested=row.requested,
            produced=row.produced,
            dropped=row.dropped,
            skipped=row.skipped,
            skip_reason=row.skip_reason,
            lessons_applied=row.lessons_applied or 0,
            lessons_error=row.lessons_error,
            drift_warning=row.drift_warning,
            first_attempt_passed=row.first_attempt_passed,
            saturated=row.saturated,
            error=row.error,
            created_at=row.created_at,
            started_at=row.started_at,
            finished_at=row.finished_at,
        )


class QuestionSetupOut(BaseModel):
    """A saved setup, with its newest round."""

    id: int
    curriculum_version_id: int
    approved_styles: list[SubtopicStyles]
    cell_targets: list[CellTarget]
    created_at: datetime
    latest_round: GenerationRoundOut | None

    @classmethod
    def from_row(
        cls, row: QuestionSetupRow, *, latest_round: GenerationRoundRow | None
    ) -> QuestionSetupOut:
        return cls(
            id=row.id,
            curriculum_version_id=row.curriculum_version_id,
            approved_styles=[
                SubtopicStyles(subtopic_id=int(subtopic_id), style_ids=list(style_ids))
                for subtopic_id, style_ids in (row.approved_styles or {}).items()
            ],
            cell_targets=[CellTarget.model_validate(cell) for cell in row.cell_targets or []],
            created_at=row.created_at,
            latest_round=(
                GenerationRoundOut.from_row(latest_round) if latest_round is not None else None
            ),
        )


class CurrentSetupResponse(BaseModel):
    """``GET /api/setup``: the current setup of a taxonomy, ``None`` when never set up."""

    setup: QuestionSetupOut | None


class StartRoundResponse(BaseModel):
    round_id: int


class CustomJudgeOut(BaseModel):
    """One custom rule judge."""

    id: int
    curriculum_version_id: int
    rule_text: str
    kind: CustomJudgeKind
    pattern: str | None
    enabled: bool
    created_at: datetime
    updated_at: datetime | None

    @classmethod
    def from_row(cls, row: CustomJudgeRow) -> CustomJudgeOut:
        return cls(
            id=row.id,
            curriculum_version_id=row.curriculum_version_id,
            rule_text=row.rule_text,
            kind=row.kind,
            pattern=row.pattern,
            enabled=row.enabled,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )


class CustomJudgeListResponse(BaseModel):
    judges: list[CustomJudgeOut]


class CreateCustomJudgeRequest(BaseModel):
    """``POST /api/custom-judges``. ``pattern`` is required for a ``pattern`` rule."""

    curriculum_version_id: int
    rule_text: str = Field(min_length=1, max_length=2000)
    kind: CustomJudgeKind = CustomJudgeKind.LLM
    pattern: str | None = None
    enabled: bool = True


class UpdateCustomJudgeRequest(BaseModel):
    """``PATCH /api/custom-judges/{id}``: only the fields sent are changed."""

    rule_text: str | None = Field(default=None, min_length=1, max_length=2000)
    kind: CustomJudgeKind | None = None
    pattern: str | None = None
    enabled: bool | None = None


class JobStartedResponse(BaseModel):
    """``202`` from a route that queued a background job; follow it in ``GET /api/jobs``."""

    job_id: str


class YouTubeImportRequest(BaseModel):
    """A YouTube video to import from its transcript (Task 30).

    ``transcript`` is the professor's paste, used when fetching it failed; empty means fetch.
    """

    url: str = Field(min_length=1, max_length=500)
    title: str = Field(default="", max_length=500)
    transcript: str = Field(default="", max_length=2_000_000)


class BookImportResult(BaseModel):
    """What a book import job produced: the book, as ``POST /books`` used to return it."""

    book: BookSummary


class JobOut(BaseModel):
    """One entry of the Jobs panel, whichever table the job lives in.

    ``id`` is ``job-<n>`` (bulk generation, coverage fill), ``round-<n>`` (question round) or
    ``judge-<run id>`` (judge re-run). ``link`` is a course-relative page holding the job's
    output. ``counts`` names the numbers worth showing for this kind, e.g. ``dropped``.
    ``result`` is what the old blocking response returned, for the kinds that had one:
    :class:`GenerateBatchResponse` for bulk generation, :class:`GenerationRunResponse` for a
    coverage fill, :class:`BookImportResult` for a book import,
    :class:`RegenerateQuestionResponse` for a regeneration.
    """

    id: str
    kind: Literal[
        "bulk_generation",
        "coverage_fill",
        "book_import",
        "embedding_switch",
        "source_embedding",
        "regeneration",
        "tutorial_pregeneration",
        "question_round",
        "judge_run",
    ]
    title: str
    status: Literal["queued", "running", "done", "failed", "cancelled"]
    done: int
    total: int
    counts: dict[str, int] = Field(default_factory=dict)
    error: str | None = None
    link: str | None = None
    result: (
        GenerateBatchResponse
        | GenerationRunResponse
        | BookImportResult
        | RegenerateQuestionResponse
        | None
    ) = None
    #: Whether ``POST /jobs/{id}/cancel`` would stop it (queued or running, not yet asked).
    can_cancel: bool = False
    #: A stop was asked for; a running job ends after the question in flight.
    cancel_requested: bool = False
    #: What ``POST /jobs/{id}/retry`` would start, e.g. "Retry the remaining 14";
    #: ``None`` when retrying would do nothing.
    retry_label: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None


class JobListResponse(BaseModel):
    jobs: list[JobOut]


class JudgeRerunPreviewOut(BaseModel):
    """What "Run judges" would do for the course right now."""

    enabled: bool
    #: Why a re-run cannot be started, in the professor's terms; ``None`` when it can.
    disabled_reason: str | None = None
    #: Questions a re-run would submit (passed deterministic validation, in this course).
    eligible: int
    #: A run of this course still being judged; a second one is refused until it ends.
    active_run_id: str | None = None


# -- Model settings (Task 42) ---------------------------------------------------------------

SettingSource = Literal["db", "env"]


class EmbeddingSwitchOut(BaseModel):
    """The latest embedding model switch (Task 43); the old model serves until it is done."""

    job_id: str
    model: str
    status: Literal["queued", "running", "done", "failed", "cancelled"]
    done: int
    total: int
    error: str | None = None


class RoleSettingsResponse(BaseModel):
    """One role's effective model settings. The key is only ever masked."""

    role: ModelRole
    provider: str
    model: str
    base_url: str | None
    api_key_masked: str | None
    #: Where each value comes from: a saved setting (``db``) or ``.env``.
    sources: dict[Literal["provider", "model", "base_url", "api_key"], SettingSource]
    configured: bool
    #: False for a role whose Test is not available yet (transcription, until Task 29).
    testable: bool
    #: Embeddings only: the latest switch to a new model, until a later one replaces it.
    switch: EmbeddingSwitchOut | None = None


class ProviderOut(BaseModel):
    """One provider as the app calls it (ADR-068). The key is only ever masked."""

    id: LLMRoute
    label: str
    base_url: str | None
    #: True for Azure and custom: the endpoint is the account's own and has to be entered.
    base_url_required: bool
    api_key_masked: str | None
    #: The chat model a role on this provider uses when it names none.
    chat_model: str | None
    #: The embedding model it offers by default, if any.
    embedding_model: str | None
    #: Whether a role can embed with it at all.
    embeds: bool
    lists_models: bool
    #: Has a URL and key, so roles can use it and it can be the default.
    configured: bool
    #: Which values were saved on the Settings screen rather than coming from ``.env``.
    saved: list[Literal["base_url", "api_key", "chat_model"]]


class ProviderUpdate(BaseModel):
    """A provider's values to test and save. Empty or ``null`` keeps what is there."""

    model_config = ConfigDict(extra="forbid")

    base_url: str | None = Field(default=None, max_length=500)
    api_key: str | None = Field(default=None, max_length=500)
    chat_model: str | None = Field(default=None, max_length=200)


class ModelSettingsResponse(BaseModel):
    roles: list[RoleSettingsResponse]
    providers: list[ProviderOut]
    #: Whether the current account may test and save (a superuser).
    can_edit: bool
    #: The default provider every role without its own saved settings calls, and where that
    #: choice comes from: the Settings screen (``db``) or ``LLM_ROUTE`` (``env``).
    route: LLMRoute
    route_source: SettingSource


class RouteUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    route: LLMRoute


class RoleSettingsUpdate(BaseModel):
    """A role's settings to test or save. ``null`` means "use .env" for that field."""

    model_config = ConfigDict(extra="forbid")

    provider: str | None = None
    model: str | None = Field(default=None, max_length=200)
    base_url: str | None = Field(default=None, max_length=500)
    #: A new key. ``null`` keeps the saved key (or ``.env``'s); see ``clear_api_key``.
    api_key: str | None = Field(default=None, max_length=500)
    clear_api_key: bool = False

    @field_validator("provider", "model", "base_url", "api_key")
    @classmethod
    def _blank_is_none(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class RoleSettingsSave(RoleSettingsUpdate):
    #: From a passing ``POST /settings/{role}/test`` of exactly this configuration.
    test_token: str


class SettingsTestResponse(BaseModel):
    ok: bool
    error: str | None = None
    dimension: int | None = None
    test_token: str | None = None


class ProviderModel(BaseModel):
    id: str
    name: str
    # What the picker shows beside each model; None when the provider does not say.
    context_length: int | None = None
    prompt_price: float | None = None  # USD per million input tokens
    completion_price: float | None = None  # USD per million output tokens


# --------------------------------------------------------------- generation runs (ADR-066)


class WholeBookSpec(BaseModel):
    """One instruction for every chunk of a book's current version."""

    book_id: int
    easy: int = Field(default=0, ge=0, le=20)
    medium: int = Field(default=0, ge=0, le=20)
    hard: int = Field(default=0, ge=0, le=20)
    question_types: list[QuestionType] = Field(default_factory=list)

    def for_chunk(self, chunk_id: str) -> ChunkGenerationSpec:
        return ChunkGenerationSpec(chunk_id=chunk_id, **self.model_dump(exclude={"book_id"}))


class ChunksRunTarget(BaseModel):
    """Questions from chosen chunks: a spec sheet, or one instruction for a whole book."""

    kind: Literal["chunks"] = "chunks"
    chunks: list[ChunkGenerationSpec] = Field(default_factory=list)
    whole_book: WholeBookSpec | None = None
    curriculum_version_id: int | None = None
    seed: str | None = None

    @model_validator(mode="after")
    def _one_selection(self) -> ChunksRunTarget:
        if bool(self.chunks) == (self.whole_book is not None):
            raise ValueError("Give either chunks or whole_book, not both and not neither.")
        return self


class GapsRunTarget(BaseModel):
    """One multiple-choice question per coverage gap (``POST /coverage/generation-runs``)."""

    kind: Literal["gaps"] = "gaps"
    targets: list[CoverageTargetRef] = Field(min_length=1)


class SetupCellsRunTarget(BaseModel):
    """The next round of a question setup, for cells still below target (``POST /rounds``)."""

    kind: Literal["setup_cells"] = "setup_cells"
    setup_id: int
    size: int = Field(default=10, ge=1, le=50)


class RegenerateRunTarget(BaseModel):
    """A new question from an existing one, with instructor feedback (ADR-002)."""

    kind: Literal["regenerate"] = "regenerate"
    question_id: int
    feedback: str = Field(min_length=1, max_length=4000)
    professor_id: int | None = None


RunTarget = Annotated[
    ChunksRunTarget | GapsRunTarget | SetupCellsRunTarget | RegenerateRunTarget,
    Field(discriminator="kind"),
]


class GenerationRunRequest(BaseModel):
    """``POST /api/generation-runs``: one target kind per run (ADR-066)."""

    target: RunTarget
    #: Plan and price the run: no model call, no row written.
    dry_run: bool = False


class GenerationRunStarted(BaseModel):
    """``202``: the run is queued. Follow ``job_id`` in ``GET /api/jobs``."""

    kind: str
    #: ``job-N`` for a background job, ``round-N`` for a question round, as Jobs lists them.
    job_id: str
    #: Set for ``setup_cells``: poll ``GET /api/rounds/{round_id}``.
    round_id: int | None = None


class PlannedRunQuestion(BaseModel):
    """One question a run would ask for. Which fields are set depends on the kind."""

    difficulty: Difficulty | None = None
    question_type: QuestionType | None = None
    chunk_id: str | None = None
    subtopic_id: int | None = None
    style_id: str | None = None
    question_id: int | None = None


class GenerationRunTotals(BaseModel):
    """What a run costs on the first attempt of every question.

    A question that fails a check is retried, up to ``max_attempts_per_question`` times, so
    the real count can be higher. ``judge_calls`` is ``None`` for a round: its judges are
    the setup's enabled judges and rules, run inside the retry loop.
    """

    questions_to_create: int
    generation_calls: int
    judge_calls: int | None
    max_attempts_per_question: int
    identical_repeats: int = 0


class GenerationRunPlan(BaseModel):
    """``200`` for ``dry_run``: the planned questions and their cost. Nothing was run."""

    kind: str
    planned: list[PlannedRunQuestion]
    totals: GenerationRunTotals


# ------------------------------------------------------------------ tutorials (Phase 5)


class TutorialRecipeListResponse(BaseModel):
    """``GET /api/tutorial-recipes``: the recipes of the course's subject."""

    subject: str
    recipes: list[TutorialRecipe]
    #: ``recipe_id -> approved`` in the taxonomy asked about (``curriculum_version_id``);
    #: a recipe missing here is undecided.
    decisions: dict[str, bool] = Field(default_factory=dict)
    #: Per-recipe stats in this course (Task 28); a recipe missing here has none yet.
    stats: dict[str, TutorialRecipeStatsOut] = Field(default_factory=dict)
    #: Live tutorials (``app/tutorials/live.py``): students get bank blocks as soon as they
    #: pass their checks, with no approval step, and missing ones are written on demand.
    live: bool = False
    #: Video-clip recipes the course cannot use yet: it has no playable video.
    needs_video: list[str] = Field(default_factory=list)


class TutorialRecipeStatsOut(BaseModel):
    """How a recipe has done: professors' decisions and students' next answers."""

    decided: int
    approval_rate: float | None
    #: Blocks shown whose next answer is known.
    outcomes: int
    next_correct_rate: float | None
    #: What the composer weighs it by; 0 means it is no longer chosen.
    weight: float


class TutorialPregenerationRequest(BaseModel):
    """``POST /api/tutorial-pregeneration``: every missing block of a taxonomy."""

    curriculum_version_id: int
    #: Only these recipes; all of the subject's when omitted.
    recipe_ids: list[str] | None = None
    #: Plan and price it: no model call, no row written.
    dry_run: bool = False


class PlannedTutorialBlock(BaseModel):
    subtopic_id: int
    recipe_id: str
    guidance_level: GuidanceLevel


class TutorialPregenerationPlan(BaseModel):
    """``200`` for ``dry_run``. ``generation_calls`` counts first attempts; an invalid block
    gets one repair retry, so at most ``generation_calls * max_attempts_per_block``."""

    planned: list[PlannedTutorialBlock]
    blocks_to_create: int
    #: Blocks of the plan the bank already holds, skipped.
    already_made: int
    generation_calls: int
    max_attempts_per_block: int


class TutorialRecipeDecisionRequest(BaseModel):
    """``PUT /api/tutorial-recipes/{recipe_id}/decision``: approve or reject a recipe."""

    curriculum_version_id: int
    approved: bool


class TutorialRecipeDecisionOut(BaseModel):
    recipe_id: str
    curriculum_version_id: int
    approved: bool
    #: Bank blocks whose status the decision changed.
    blocks_changed: int


class GenerateTutorialBlockRequest(BaseModel):
    """``POST /api/tutorial-blocks``: generate one block of a recipe for a subtopic."""

    subtopic_id: int
    recipe_id: str
    guidance_level: GuidanceLevel
    #: For a recipe that traces code: this program instead of one the model writes.
    code: str | None = None


class ExperimentalRecipeOut(BaseModel):
    """A recipe from the experimental recipe builder: its YAML and the fields a list shows."""

    id: int
    recipe_id: str
    name: str
    summary: str
    renderer: TutorialRenderer
    yaml: str
    updated_at: datetime
    #: The parsed recipe, so the page can show it without reading YAML.
    recipe: TutorialRecipe
    #: On a save: bank blocks hidden because the edit changed how the recipe writes them.
    blocks_retired: int = 0
    #: On a save: examples kept as the recipe's first blocks.
    examples_kept: int = 0


class ExperimentalRecipeExample(BaseModel):
    """A block shown while making the recipe (``POST /try``), sent back to keep on save."""

    model_config = ConfigDict(extra="forbid")

    subtopic_id: int
    guidance_level: GuidanceLevel
    payload: dict[str, Any]
    chunk_ids: list[str] = Field(min_length=1, max_length=50)
    model: str = Field(default="", max_length=200)


class ExperimentalRecipeYaml(BaseModel):
    model_config = ConfigDict(extra="forbid")

    yaml: str = Field(min_length=1, max_length=20_000)
    #: Examples written from this exact YAML, kept as its first blocks; each is checked again.
    examples: list[ExperimentalRecipeExample] = Field(default_factory=list, max_length=10)


class ExperimentalRecipeDraftRequest(BaseModel):
    """What the professor asks for; with ``current_yaml``, a revision of that recipe."""

    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=3, max_length=4_000)
    current_yaml: str | None = Field(default=None, max_length=20_000)


class ExperimentalRecipeDraftOut(BaseModel):
    yaml: str
    #: Empty when the draft is valid; otherwise what is still wrong after the repair retry.
    problems: list[str]
    #: The parsed recipe; ``None`` while the draft is invalid.
    recipe: TutorialRecipe | None


class ExperimentalRecipeTryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    yaml: str = Field(min_length=1, max_length=20_000)
    subtopic_id: int
    guidance_level: GuidanceLevel


class ExperimentalRecipeTryOut(BaseModel):
    """One block written from the recipe, never saved. ``error`` when it stayed invalid."""

    model_config = ConfigDict(from_attributes=True)

    renderer: TutorialRenderer
    guidance_level: GuidanceLevel
    payload: dict[str, Any]
    chunk_ids: list[str]
    error: str | None
    model: str


class TutorialBlockOut(BaseModel):
    """One generated tutorial block; ``payload`` follows ``renderer``'s contract."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    subtopic_id: int
    recipe_id: str
    guidance_level: GuidanceLevel
    renderer: TutorialRenderer
    payload: dict[str, Any]
    chunk_ids: list[str]
    status: TutorialBlockStatus
    error: str | None
    model: str
    created_at: datetime


class StyleVisibilityCount(BaseModel):
    style_id: str
    approved: int
    hidden: int


class TypeVisibilityCount(BaseModel):
    question_type: QuestionType
    approved: int
    hidden: int


class CellVisibilityCount(BaseModel):
    """Questions tagged with one subtopic, at one difficulty, in one style (``None``: no style)."""

    subtopic_id: int
    style_id: str | None
    difficulty: Difficulty
    approved: int
    hidden: int


class QuestionVisibilityResponse(BaseModel):
    """``GET /api/question-visibility``: approved and hidden questions (ADR-070).

    ``by_style`` and ``by_type`` cover the whole course; ``by_cell`` only the taxonomy named
    by ``curriculum_version_id`` (empty when none is named).
    """

    by_style: list[StyleVisibilityCount]
    by_type: list[TypeVisibilityCount]
    by_cell: list[CellVisibilityCount]


class SetQuestionVisibilityRequest(BaseModel):
    """Hide approved questions from students, or show hidden ones again (ADR-070).

    Name ``style_ids`` or ``question_types``, not both. ``subtopic_id`` narrows to questions
    tagged with that subtopic; without it the whole course.
    """

    hidden: bool
    style_ids: list[str] = Field(default_factory=list)
    question_types: list[QuestionType] = Field(default_factory=list)
    subtopic_id: int | None = None


class SetQuestionVisibilityResponse(BaseModel):
    changed: int


# -- Course assistant chats (ADR-075) ------------------------------------------------------------


class AgentThreadSummary(BaseModel):
    id: str
    title: str
    updated_at: datetime


class AgentThreadListResponse(BaseModel):
    """The professor's chats in this course, most recently used first."""

    threads: list[AgentThreadSummary]


class AgentThreadOut(AgentThreadSummary):
    #: The chat's AG-UI messages, as the panel saved them.
    messages: list[dict[str, Any]]


class AgentThreadSave(BaseModel):
    messages: list[dict[str, Any]]

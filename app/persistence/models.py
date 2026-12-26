"""ORM tables.

Deliberately minimal: only the tables the professor content pipeline needs to
exist now. This is *not* an attempt to design the final schema. Columns that
belong to deferred features (extracted book structure, generator artefacts,
student progress) are absent on purpose and will be added with the feature that
needs them.
"""

from __future__ import annotations

import secrets
import threading
import uuid
from datetime import UTC, datetime, timedelta

from fastapi_users_db_sqlalchemy import SQLAlchemyBaseUserTableUUID
from fastapi_users_db_sqlalchemy.access_token import SQLAlchemyBaseAccessTokenTableUUID
from fastapi_users_db_sqlalchemy.generics import GUID
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Dialect,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    and_,
    true,
)
from sqlalchemy.ext.associationproxy import AssociationProxy, association_proxy
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.assessment.catalog import LEGACY_SUBJECT
from app.domain.books import ExtractionWarning
from app.domain.enums import (
    BookStatus,
    CalibrationLabel,
    ChunkSourceKind,
    ConceptConfidence,
    CurriculumItemStatus,
    CurriculumStatus,
    CustomJudgeKind,
    Difficulty,
    EvaluationTrigger,
    GeneratorKind,
    GuidanceLevel,
    GuidelineStatus,
    JobKind,
    JudgeBatchStatus,
    JudgeMetricId,
    QuadrantCell,
    QuestionKind,
    QuestionStatus,
    QuestionType,
    RejectionReason,
    ReviewDecision,
    RoundStatus,
    SourceFormat,
    StructureConfidence,
    StructureSource,
    TutorialBlockStatus,
    TutorialRenderer,
    VideoAvailability,
)
from app.domain.mastery import DEFAULT_BKT_PARAMETERS, INITIAL_SUBTOPIC_WEAKNESS
from app.domain.questions import DEFAULT_PRIORITY, GenerationAttempt, QuestionValidationReport
from app.persistence.database import Base
from app.persistence.types import (
    EnumList,
    JsonList,
    JsonObject,
    OptionalJsonList,
    PydanticList,
    PydanticObject,
    StrEnumType,
)

_now_lock = threading.Lock()
_last_now = datetime.min.replace(tzinfo=UTC)


def _now() -> datetime:
    """UTC time strictly later than the previous stamp from this process.

    Professor reviews are paired with the evaluation that preceded them by
    ``created_at``. A stalled clock (Windows often repeats a timestamp for about
    a millisecond) would let a later re-judge share the review's stamp and be
    read as the verdict the professor actually saw.
    """
    global _last_now
    with _now_lock:
        current = datetime.now(UTC)
        if current <= _last_now:
            current = _last_now + timedelta(microseconds=1)
        _last_now = current
        return current


def _new_resume_token() -> str:
    """An unguessable handle a student's browser keeps to prove who it is.

    43 URL-safe characters (32 bytes of ``secrets``). It is the only credential
    in the student half of the application (ADR-041): the professor picker is by
    name and the join link is anonymous, so a returning learner is recognised by
    this token alone rather than by re-typing a name that the uniqueness rule
    would then reject.
    """
    return secrets.token_urlsafe(32)


class _NullableReviewIds(JsonList):
    """Only explicit review corrections preserve SQL NULL as no observation."""

    cache_ok = True

    def process_bind_param(self, value: list | None, dialect: Dialect) -> str | None:
        return None if value is None else super().process_bind_param(value, dialect)

    def process_result_value(self, value: str | None, dialect: Dialect) -> list | None:
        return None if value is None else super().process_result_value(value, dialect)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


#: JSON-bearing attributes name their database column explicitly (the first
#: positional argument to ``mapped_column``) so the attribute can read as what it
#: holds -- ``question.content`` is a ``dict`` -- while the stored column keeps
#: its original ``*_json`` name. Nothing about an existing database file changes.


class CourseRow(TimestampMixin, Base):
    """A course: the workspace a professor's books and taxonomies belong to.

    Only books and curriculum versions carry ``course_id`` directly. Everything
    else reaches its course through one of them -- chapters and sections through
    their book, topics and subtopics through their version, and questions and
    question sets through the curriculum version they are generated or frozen
    against (generation always requires one, see ``app/generation/spec.py``).
    """

    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, default=None)
    #: The account that owns it, and so the only one that can reach it (ADR-058, ADR-060).
    #: ``NULL`` (a deleted owner, or a row from before 0009) means no account reaches it:
    #: every check compares with ``=``, which a ``NULL`` never satisfies.
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID, ForeignKey("user.id", ondelete="SET NULL"), default=None, index=True
    )
    #: Subject preset it was created from (``app.assessment.catalog.SUBJECTS``); ``None`` is
    #: treated as the legacy Intro Python subject.
    subject: Mapped[str | None] = mapped_column(String(50), default=None)
    #: The question types the professor chose: the AI generates only these (ADR-054).
    question_types: Mapped[list[str]] = mapped_column(
        "question_types_json", JsonList, default=list, nullable=True
    )
    #: Worked out from ``question_types`` on save, never chosen directly.
    capabilities: Mapped[list[str]] = mapped_column(
        "capabilities_json", JsonList, default=list, nullable=True
    )
    #: Whether new questions may carry a figure (ADR-080). Off, every style is generated as
    #: text only; questions already written keep their figures.
    figures_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    #: The question blueprints (``app.assessment.blueprints``) enabled for this course
    #: (ADR-086). ``None`` for a course that has not chosen any (it keeps ``question_types``).
    allowed_blueprints: Mapped[list[str] | None] = mapped_column(
        "allowed_blueprints_json", OptionalJsonList, default=None, nullable=True
    )
    #: How often each question type is drawn when a question is generated (ADR-101): question
    #: type id -> 1 (fewer) .. 5 (more); a missing type sits at the middle. Read at draw time
    #: only, so a change steers new questions and never touches existing ones.
    question_type_weights: Mapped[dict | None] = mapped_column(
        "question_type_weights_json", JsonObject, default=None, nullable=True
    )


class BookRow(TimestampMixin, Base):
    """An imported textbook, as declared by its book JSON document."""

    __tablename__ = "books"

    id: Mapped[int] = mapped_column(primary_key=True)
    #: Nullable only for rows built outside the API (scripts, unit tests); every
    #: book the API imports names the course it was imported into.
    course_id: Mapped[int | None] = mapped_column(
        ForeignKey("courses.id"), default=None, index=True
    )
    title: Mapped[str] = mapped_column(String(500))
    #: Only populated when the document states an author. Never inferred.
    author: Mapped[str | None] = mapped_column(String(500), default=None)

    original_filename: Mapped[str] = mapped_column(String(500))
    #: Name of the retained file inside the configured upload directory. The
    #: uploaded document is kept so an import is reproducible from its exact input.
    stored_filename: Mapped[str | None] = mapped_column(String(500), default=None)
    source_format: Mapped[SourceFormat] = mapped_column(
        StrEnumType(SourceFormat, 16), default=SourceFormat.BOOK_JSON
    )
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, default=None)
    checksum_sha256: Mapped[str | None] = mapped_column(String(64), default=None)
    #: Provenance declared by the document: what it was made from, and by what.
    source_filename: Mapped[str | None] = mapped_column(String(500), default=None)
    producer: Mapped[str | None] = mapped_column(String(200), default=None)

    status: Mapped[BookStatus] = mapped_column(
        StrEnumType(BookStatus, 32), default=BookStatus.IMPORTED
    )
    page_count: Mapped[int | None] = mapped_column(Integer, default=None)
    notes: Mapped[str | None] = mapped_column(Text, default=None)
    #: Document-level warnings declared by the imported document.
    warnings: Mapped[list[ExtractionWarning]] = mapped_column(
        "warnings_json", PydanticList(ExtractionWarning), default=list, nullable=True
    )
    imported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    #: The chunk version retrieval and listings read. ``None`` for a book imported before
    #: chunks existed, which has sections only. Older versions' chunks are kept, never
    #: rewritten, so ids stored on questions and frozen sets keep resolving.
    current_version: Mapped[int | None] = mapped_column(Integer, default=None)
    #: A YouTube source only (``SourceFormat.YOUTUBE``): the 11-character video id, and whether
    #: the video can still be embedded, as of ``availability_checked_at`` (Task 30).
    video_id: Mapped[str | None] = mapped_column(String(32), default=None)
    video_availability: Mapped[VideoAvailability | None] = mapped_column(
        StrEnumType(VideoAvailability, 16), default=None
    )
    availability_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )

    chapters: Mapped[list[BookChapterRow]] = relationship(
        back_populates="book",
        cascade="all, delete-orphan",
        order_by="BookChapterRow.position",
    )
    # The book owns its sections: a section that belongs to no chapter must still
    # be deleted with the book, so the cascade lives here rather than on chapter.
    sections: Mapped[list[BookSectionRow]] = relationship(
        back_populates="book",
        cascade="all, delete-orphan",
        order_by="BookSectionRow.position",
    )
    chunks: Mapped[list[ChunkRow]] = relationship(
        back_populates="book",
        cascade="all, delete-orphan",
        order_by="(ChunkRow.book_version, ChunkRow.ordinal)",
    )


class ChunkRow(Base):
    """One chunk of a book version: the unit retrieval, generation and citations use.

    Immutable once written (see :mod:`app.domain.chunks`). ``id`` is
    :func:`~app.domain.chunks.make_chunk_id`; ``content_hash`` is the SHA-256 of ``text``.
    Page numbers are nullable because a DOCX has none.
    """

    __tablename__ = "chunks"
    __table_args__ = (UniqueConstraint("book_id", "book_version", "ordinal"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    book_version: Mapped[int] = mapped_column(Integer)
    ordinal: Mapped[int] = mapped_column(Integer)
    page_start: Mapped[int | None] = mapped_column(Integer, default=None)
    page_end: Mapped[int | None] = mapped_column(Integer, default=None)
    heading_path: Mapped[list[str]] = mapped_column(
        "heading_path_json", JsonList, default=list, nullable=True
    )
    text: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    source_kind: Mapped[ChunkSourceKind] = mapped_column(
        StrEnumType(ChunkSourceKind, 16), default=ChunkSourceKind.BOOK
    )
    #: Set for a video chunk only (Phase 7).
    start_seconds: Mapped[float | None] = mapped_column(Float, default=None)
    end_seconds: Mapped[float | None] = mapped_column(Float, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    book: Mapped[BookRow] = relationship(back_populates="chunks")
    #: SQLite here does not enforce ``ON DELETE CASCADE``, so the ORM deletes them.
    embeddings: Mapped[list[ChunkEmbeddingRow]] = relationship(cascade="all, delete-orphan")


class BookChapterRow(Base):
    """A chapter of a book. ``title`` is NULL when no heading was found."""

    __tablename__ = "book_chapters"

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)

    number: Mapped[str | None] = mapped_column(String(32), default=None)
    title: Mapped[str | None] = mapped_column(String(500), default=None)
    position: Mapped[int] = mapped_column(Integer, default=0)
    start_page: Mapped[int | None] = mapped_column(Integer, default=None)
    end_page: Mapped[int | None] = mapped_column(Integer, default=None)
    structure_source: Mapped[StructureSource] = mapped_column(StrEnumType(StructureSource, 32))
    #: Stored rather than derived, because a document may declare a confidence
    #: that differs from the one its source value implies.
    structure_confidence: Mapped[StructureConfidence] = mapped_column(
        StrEnumType(StructureConfidence, 16)
    )

    book: Mapped[BookRow] = relationship(back_populates="chapters")
    # Read-only grouping view; the book owns the section rows.
    sections: Mapped[list[BookSectionRow]] = relationship(
        back_populates="chapter",
        order_by="BookSectionRow.position",
        viewonly=True,
    )


class BookSectionRow(Base):
    """One instructional section: the unit generation will cite.

    ``text`` holds the whole section, not a fixed-size chunk. Any chunking for
    model-context reasons happens downstream and is not stored here.
    """

    __tablename__ = "book_sections"

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    chapter_id: Mapped[int | None] = mapped_column(
        ForeignKey("book_chapters.id", ondelete="CASCADE"), default=None, index=True
    )

    number: Mapped[str | None] = mapped_column(String(32), default=None)
    #: NULL when the document had no heading here. Never a fabricated title.
    title: Mapped[str | None] = mapped_column(String(500), default=None)
    position: Mapped[int] = mapped_column(Integer, default=0)

    text: Mapped[str] = mapped_column(Text, default="")
    char_count: Mapped[int] = mapped_column(Integer, default=0)
    start_page: Mapped[int | None] = mapped_column(Integer, default=None)
    end_page: Mapped[int | None] = mapped_column(Integer, default=None)

    structure_source: Mapped[StructureSource] = mapped_column(StrEnumType(StructureSource, 32))
    structure_confidence: Mapped[StructureConfidence] = mapped_column(
        StrEnumType(StructureConfidence, 16)
    )
    warnings: Mapped[list[ExtractionWarning]] = mapped_column(
        "warnings_json", PydanticList(ExtractionWarning), default=list, nullable=True
    )

    book: Mapped[BookRow] = relationship(back_populates="sections")
    chapter: Mapped[BookChapterRow | None] = relationship(back_populates="sections")


class SectionEmbeddingRow(Base):
    """A cached embedding vector for one book section.

    A *derived* index, not source data: it can be rebuilt from
    ``book_sections.text`` at any time by ``scripts/embed_sections.py``. It lives
    in its own table -- never a column on ``book_sections`` -- so dropping and
    rebuilding it never touches source data.

    ``content_hash`` is the SHA-256 of the section text the vector was built
    from, so a re-run re-embeds only the sections whose text changed. ``model``
    and ``dim`` are recorded so a later model swap is detectable rather than
    silently mixing vector spaces.
    """

    __tablename__ = "section_embeddings"

    id: Mapped[int] = mapped_column(primary_key=True)
    section_id: Mapped[int] = mapped_column(
        ForeignKey("book_sections.id", ondelete="CASCADE"), unique=True, index=True
    )
    model: Mapped[str] = mapped_column(String(128))
    dim: Mapped[int] = mapped_column(Integer)
    #: Raw little-endian float32 bytes (numpy ``tobytes``); ``dim`` floats long.
    vector: Mapped[bytes] = mapped_column(LargeBinary)
    content_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ChunkEmbeddingRow(Base):
    """A cached embedding vector for one chunk, in one embedding model's space.

    Derived, like ``section_embeddings``: rebuilt from ``chunks`` on demand. One row per
    (chunk, model), so switching the embedding model embeds afresh and switching back
    reuses the old vectors. ``content_hash`` is the SHA-256 of the exact text embedded
    (heading path plus chunk text).
    """

    __tablename__ = "chunk_embeddings"
    __table_args__ = (UniqueConstraint("chunk_id", "model"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    chunk_id: Mapped[str] = mapped_column(ForeignKey("chunks.id", ondelete="CASCADE"), index=True)
    model: Mapped[str] = mapped_column(String(128))
    dim: Mapped[int] = mapped_column(Integer)
    #: Raw little-endian float32 bytes (numpy ``tobytes``); ``dim`` floats long.
    vector: Mapped[bytes] = mapped_column(LargeBinary)
    content_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ModelSettingRow(Base):
    """One role's model settings, overriding ``.env`` field by field (``app.settings_store``).

    A null field keeps the ``.env`` value. ``api_key_encrypted`` is Fernet ciphertext; the
    plaintext key is never stored.
    """

    __tablename__ = "model_settings"

    role: Mapped[str] = mapped_column(String(32), primary_key=True)
    provider: Mapped[str | None] = mapped_column(String(32), default=None)
    model: Mapped[str | None] = mapped_column(String(200), default=None)
    base_url: Mapped[str | None] = mapped_column(String(500), default=None)
    api_key_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary, default=None)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        GUID, ForeignKey("user.id", ondelete="SET NULL"), default=None
    )
    #: On the pending ``embeddings`` row only: the re-embedding job that will activate it.
    job_id: Mapped[int | None] = mapped_column(
        ForeignKey("background_jobs.id", ondelete="SET NULL"), default=None
    )


class CurriculumVersionRow(TimestampMixin, Base):
    """A proposed or approved Topic -> Subtopic snapshot."""

    __tablename__ = "curriculum_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    #: Nullable for the same reason as ``BookRow.course_id``.
    course_id: Mapped[int | None] = mapped_column(
        ForeignKey("courses.id"), default=None, index=True
    )
    label: Mapped[str] = mapped_column(String(200))
    status: Mapped[CurriculumStatus] = mapped_column(
        StrEnumType(CurriculumStatus, 32), default=CurriculumStatus.PROPOSED
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    #: Which books grounded this proposal. A professor reviewing a proposal
    #: needs to know what it was derived from.
    source_book_ids: Mapped[list[int]] = mapped_column(
        "source_book_ids_json", JsonList, default=list, nullable=True
    )
    #: Provider and model that produced it, e.g. "openrouter/deepseek/deepseek-chat".
    #: Never a credential. Empty for a version not built by the proposer.
    generated_by: Mapped[str | None] = mapped_column(String(200), default=None)
    #: Stage versions and counts retained from the removed LLM proposal
    #: pipeline. Kept as a plain object because its shape belongs to
    #: :mod:`app.curriculum.display`, which persistence must not import.
    extraction_metadata: Mapped[dict | None] = mapped_column(
        "extraction_metadata_json", JsonObject, default=None
    )
    #: Caveats about this proposal (sections skipped, candidates the normalizer
    #: dropped). Shown to the professor rather than logged and forgotten.
    warnings: Mapped[list[dict]] = mapped_column(
        "warnings_json", JsonList, default=list, nullable=True
    )

    #: The topics a professor can see: every one that has not been soft-deleted (ADR-050).
    #: Reading and appending go through this, so nothing that walks a tree needs to know that
    #: deletion exists.
    topics: Mapped[list[TopicRow]] = relationship(
        back_populates="curriculum_version",
        cascade="all, delete-orphan",
        order_by="TopicRow.position",
        primaryjoin=lambda: and_(
            CurriculumVersionRow.id == TopicRow.curriculum_version_id,
            TopicRow.review_status != CurriculumItemStatus.DELETED,
        ),
    )
    #: Every topic row, deleted ones included. Read-only: it exists for the two jobs that must
    #: see hidden rows, restoring one that is added back and removing a version for good.
    all_topics: Mapped[list[TopicRow]] = relationship(
        viewonly=True,
        order_by="TopicRow.position",
        primaryjoin="CurriculumVersionRow.id == TopicRow.curriculum_version_id",
    )


class TopicRow(Base):
    """A topic. BKT mastery will be tracked per topic."""

    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(primary_key=True)
    curriculum_version_id: Mapped[int] = mapped_column(
        ForeignKey("curriculum_versions.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text, default=None)
    position: Mapped[int] = mapped_column(Integer, default=0)

    #: Derived from source-declared labels, not from ``name`` -- see
    #: :mod:`app.curriculum.stable_ids`. Renaming a topic must not change its
    #: identity, or the professor's edits would look like new topics.
    stable_id: Mapped[str | None] = mapped_column(String(64), default=None, index=True)
    review_status: Mapped[CurriculumItemStatus] = mapped_column(
        StrEnumType(CurriculumItemStatus, 16), default=CurriculumItemStatus.PROPOSED
    )

    curriculum_version: Mapped[CurriculumVersionRow] = relationship(back_populates="topics")
    #: The subtopics not soft-deleted (ADR-050); see ``CurriculumVersionRow.topics``.
    subtopics: Mapped[list[SubtopicRow]] = relationship(
        back_populates="topic",
        cascade="all, delete-orphan",
        order_by="SubtopicRow.position",
        primaryjoin=lambda: and_(
            TopicRow.id == SubtopicRow.topic_id,
            SubtopicRow.review_status != CurriculumItemStatus.DELETED,
        ),
    )
    #: Every subtopic row, deleted ones included; read-only.
    all_subtopics: Mapped[list[SubtopicRow]] = relationship(
        viewonly=True,
        order_by="SubtopicRow.position",
        primaryjoin="TopicRow.id == SubtopicRow.topic_id",
    )


class SubtopicRow(Base):
    """A subtopic. Weakness will be tracked per subtopic.

    The provenance columns exist because a professor cannot review a proposed
    subtopic without seeing what it was derived from: which wordings across which
    books were merged into it, and why.
    """

    __tablename__ = "subtopics"

    id: Mapped[int] = mapped_column(primary_key=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text, default=None)
    position: Mapped[int] = mapped_column(Integer, default=0)

    stable_id: Mapped[str | None] = mapped_column(String(64), default=None, index=True)
    review_status: Mapped[CurriculumItemStatus] = mapped_column(
        StrEnumType(CurriculumItemStatus, 16), default=CurriculumItemStatus.PROPOSED
    )
    #: The differing book wordings that normalised to this subtopic.
    candidate_labels: Mapped[list[str]] = mapped_column(
        "candidate_labels_json", JsonList, default=list, nullable=True
    )
    #: Why those wordings were judged to be the same concept. Auditable prose.
    grouping_reason: Mapped[str | None] = mapped_column(Text, default=None)
    confidence: Mapped[ConceptConfidence | None] = mapped_column(
        StrEnumType(ConceptConfidence, 16), default=None
    )

    topic: Mapped[TopicRow] = relationship(back_populates="subtopics")
    evidence: Mapped[list[SubtopicEvidenceRow]] = relationship(
        back_populates="subtopic",
        cascade="all, delete-orphan",
        order_by="SubtopicEvidenceRow.position",
    )


class SubtopicEvidenceRow(Base):
    """One chunk that supports a proposed subtopic, with what it showed.

    This is the traceability record for curriculum proposal: every subtopic the
    system invents must point back at real text of real books. Without it a
    proposed subtopic is an assertion the professor cannot check.

    ``section_id`` is legacy: evidence written before chunks names a section and no chunk.
    """

    __tablename__ = "subtopic_evidence"

    id: Mapped[int] = mapped_column(primary_key=True)
    subtopic_id: Mapped[int] = mapped_column(
        ForeignKey("subtopics.id", ondelete="CASCADE"), index=True
    )
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    section_id: Mapped[int | None] = mapped_column(
        ForeignKey("book_sections.id", ondelete="CASCADE"), default=None, index=True
    )
    chunk_id: Mapped[str | None] = mapped_column(
        ForeignKey("chunks.id", ondelete="CASCADE"), default=None, index=True
    )

    #: The label this chunk's own analysis used, before normalisation.
    candidate_label: Mapped[str] = mapped_column(String(300))
    #: What the chunk actually teaches, in the analysis's words.
    definition: Mapped[str | None] = mapped_column(Text, default=None)
    #: Short representative excerpts drawn from the chunk.
    quotes: Mapped[list[str]] = mapped_column("quotes_json", JsonList, default=list, nullable=True)
    #: Denormalised one-line citation, so listing evidence needs no extra joins.
    citation: Mapped[str] = mapped_column(String(1000), default="")
    position: Mapped[int] = mapped_column(Integer, default=0)

    subtopic: Mapped[SubtopicRow] = relationship(back_populates="evidence")
    book: Mapped[BookRow] = relationship()
    chunk: Mapped[ChunkRow | None] = relationship()


class QuestionRow(TimestampMixin, Base):
    """A generated question, with its generated original retained."""

    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Grounding in an approved curriculum.
    curriculum_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("curriculum_versions.id", ondelete="SET NULL"), default=None
    )
    topic_id: Mapped[int | None] = mapped_column(
        ForeignKey("topics.id", ondelete="SET NULL"), default=None
    )

    kind: Mapped[QuestionKind] = mapped_column(
        StrEnumType(QuestionKind, 32), default=QuestionKind.TESTABLE_PROGRAM
    )
    question_type: Mapped[QuestionType | None] = mapped_column(
        StrEnumType(QuestionType, 32), default=None
    )
    #: The registered blueprint (``app.assessment.blueprints``) this question is (ADR-086).
    #: ``None`` for a question written before blueprints, which keeps the ``question_type`` path.
    blueprint_id: Mapped[str | None] = mapped_column(String(64), default=None, index=True)
    difficulty: Mapped[Difficulty] = mapped_column(
        StrEnumType(Difficulty, 16), default=Difficulty.EASY
    )
    status: Mapped[QuestionStatus] = mapped_column(
        StrEnumType(QuestionStatus, 32), default=QuestionStatus.GENERATED
    )

    #: Router provenance, independent of later professor approval/rejection.
    trust_provenance: Mapped[str | None] = mapped_column(String(32), default=None)
    trust_scope_key: Mapped[str | None] = mapped_column(String(64), default=None)
    trust_sequence: Mapped[int | None] = mapped_column(Integer, default=None)
    #: Frozen judge/rule evidence at routing, protected from later re-evaluation.
    trust_snapshot: Mapped[dict | None] = mapped_column(
        "trust_snapshot_json", JsonObject, default=None
    )

    prompt: Mapped[str] = mapped_column(Text)
    reference_solution: Mapped[str | None] = mapped_column(Text, default=None)
    tests: Mapped[str | None] = mapped_column(Text, default=None)

    #: The frozen ``QuestionSpec`` this question was generated from.
    spec: Mapped[dict | None] = mapped_column("spec_json", JsonObject, default=None)
    #: The typed draft plus its grounding metadata (``sources``, ``model``).
    content: Mapped[dict | None] = mapped_column("content_json", JsonObject, default=None)
    validation_report: Mapped[QuestionValidationReport | None] = mapped_column(
        "validation_report_json", PydanticObject(QuestionValidationReport), default=None
    )
    #: Every model call that tried to produce this question (ADR-032). Empty for
    #: rows written before that decision, and for anything the generator got
    #: right first time it holds the single accepted attempt.
    generation_attempts: Mapped[list[GenerationAttempt]] = mapped_column(
        "generation_attempts_json", PydanticList(GenerationAttempt), default=list, nullable=True
    )
    #: Advisory judge output. A plain object because its shape belongs to
    #: :mod:`app.evaluation`, which persistence must not import.
    pedagogical_eval: Mapped[dict | None] = mapped_column(
        "pedagogical_eval_json", JsonObject, default=None
    )

    # Retained generated originals -- never overwritten by professor edits.
    original_prompt: Mapped[str | None] = mapped_column(Text, default=None)
    original_reference_solution: Mapped[str | None] = mapped_column(Text, default=None)
    original_tests: Mapped[str | None] = mapped_column(Text, default=None)
    #: The generated ``content["figure"]``, kept from the first professor edit that changed it.
    original_figure: Mapped[dict | None] = mapped_column(
        "original_figure_json", JsonObject, default=None
    )

    #: The question this one was regenerated from, when an instructor asked for a
    #: new version with feedback. ``NULL`` for every question generated directly.
    #: A separate row, not an edit: the source question is never mutated.
    regenerated_from_question_id: Mapped[int | None] = mapped_column(
        ForeignKey("questions.id", ondelete="SET NULL"), default=None, index=True
    )
    #: The instructor feedback threaded into the generation prompt for a
    #: regenerated question. ``NULL`` unless ``regenerated_from_question_id`` is set.
    regeneration_feedback: Mapped[str | None] = mapped_column(Text, default=None)

    # Question setup (docs/QUESTION_SETUP_PLAN.md). All three are ``NULL`` for a question
    # not generated by a setup round.
    #: The library style (``app.styles``) the question was written in. A plain string,
    #: not a foreign key: the library is versioned code data, not a table.
    style_id: Mapped[str | None] = mapped_column(String(100), default=None, index=True)
    #: The generation round that produced it.
    round_id: Mapped[int | None] = mapped_column(
        ForeignKey("generation_rounds.id", ondelete="SET NULL"), default=None, index=True
    )
    #: The subtopic the generator was *asked* for. ``subtopic_ids`` is what the question
    #: ended up tagged with; the two differ when the topic judge or the professor corrects it.
    target_subtopic_id: Mapped[int | None] = mapped_column(
        ForeignKey("subtopics.id", ondelete="SET NULL"), default=None
    )
    #: Generated on demand for one student who had nothing left to answer. Such a question
    #: may be served to that student before the professor reviews it; to anyone else only
    #: once approved.
    live_generated: Mapped[bool] = mapped_column(Boolean, default=False)
    #: A judge-failed draft kept so the professor can say whether they agree (ADR-064, m9).
    #: Never usable unless the professor approves it.
    audit: Mapped[bool] = mapped_column(Boolean, default=False)
    audit_metric: Mapped[str | None] = mapped_column(String(32), default=None)
    audit_reason: Mapped[str | None] = mapped_column(Text, default=None)
    #: What blind solvers said against the key of a round question kept on its last attempt
    #: (app/generation/solve.py). Such a question waits for the professor.
    solve_flag: Mapped[str | None] = mapped_column(Text, default=None)
    #: A computed-figure question only (ADR-080 point 3): the ``generate(seed)`` program that
    #: drew its copies (``question_variants``). Kept for the professor; never sent to a student.
    figure_program: Mapped[str | None] = mapped_column(Text, default=None)

    generator_kind: Mapped[GeneratorKind] = mapped_column(
        StrEnumType(GeneratorKind, 32), default=GeneratorKind.BASE
    )
    generator_name: Mapped[str] = mapped_column(String(200), default="unset")
    generator_version: Mapped[str] = mapped_column(String(50), default="0")

    priority: Mapped[int] = mapped_column(Integer, default=DEFAULT_PRIORITY)
    times_used: Mapped[int] = mapped_column(Integer, default=0)
    personalization_context: Mapped[dict | None] = mapped_column(
        "personalization_context_json", JsonObject, default=None
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    reviews: Mapped[list[ProfessorReviewRow]] = relationship(
        back_populates="question", cascade="all, delete-orphan"
    )
    #: Append-only judge history. ``pedagogical_eval`` above stays the current
    #: one; these are every evaluation this question has ever received.
    evaluations: Mapped[list[QuestionEvaluationRow]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="QuestionEvaluationRow.created_at.desc(), QuestionEvaluationRow.id.desc()",
    )
    #: Eagerly loaded: every reader of a question wants its subtopics, and a
    #: lazy load here is one query per row on the question list and the queue.
    subtopic_links: Mapped[list[QuestionSubtopicRow]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="QuestionSubtopicRow.id",
        lazy="selectin",
    )
    #: The subtopic ids as a plain list, readable and assignable like a column,
    #: so callers never have to build join rows by hand.
    subtopic_ids: AssociationProxy[list[int]] = association_proxy(
        "subtopic_links",
        "subtopic_id",
        creator=lambda subtopic_id: QuestionSubtopicRow(subtopic_id=subtopic_id),
    )
    #: Possible-duplicate flags raised *against* this question (m3). Eager
    #: loaded for the same reason as ``subtopic_links``: every reader of a
    #: question wants to know what it might duplicate.
    similarity_flags: Mapped[list[QuestionSimilarityRow]] = relationship(
        foreign_keys="[QuestionSimilarityRow.question_id]",
        cascade="all, delete-orphan",
        order_by="QuestionSimilarityRow.score.desc()",
        lazy="selectin",
    )


class QuestionVariantRow(TimestampMixin, Base):
    """One copy of a computed-figure question, made by its program for one seed (ADR-080).

    ``content`` is the copy's own draft fields (prompt, options, key, explanation) plus
    ``figure`` = ``{"kind": "computed", "file", "alt", "caption"}``; the SVG is a file under
    ``settings.figure_dir`` and only its key is stored. A student attempt is served one copy and
    scored against that copy's key (``StudentAttemptRow.variant_id``). A question without a
    computed figure has no rows here.
    """

    __tablename__ = "question_variants"
    __table_args__ = (
        UniqueConstraint("question_id", "ordinal", name="uq_question_variants_question_ordinal"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True
    )
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    seed: Mapped[int] = mapped_column(Integer)
    #: Position among the question's copies, from 0.
    ordinal: Mapped[int] = mapped_column(Integer)
    content: Mapped[dict] = mapped_column("content_json", JsonObject)
    prompt: Mapped[str] = mapped_column(Text)
    reference_solution: Mapped[str | None] = mapped_column(Text, default=None)


class QuestionSubtopicRow(Base):
    """One subtopic a question was tagged with.

    A question belongs to exactly one topic but may exercise several of that
    topic's subtopics, so the tag is a row rather than a column. Weakness is
    tracked per subtopic and a student's score updates every subtopic the
    question touched, which a single column could not express.

    Deleting a subtopic removes its tags and leaves the questions standing: a
    question that outlives one of its tags is still a usable question, and the
    remaining tags are still true.
    """

    __tablename__ = "question_subtopics"
    __table_args__ = (
        UniqueConstraint("question_id", "subtopic_id", name="uq_question_subtopics_pair"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True
    )
    subtopic_id: Mapped[int] = mapped_column(
        ForeignKey("subtopics.id", ondelete="CASCADE"), index=True
    )

    question: Mapped[QuestionRow] = relationship(back_populates="subtopic_links")


class QuestionSimilarityRow(Base):
    """A flagged possible duplicate, written after a generation run (coverage
    Generate m3) or when a round keeps a question that resembles one (ADR-063).

    Directional: ``question_id`` is the freshly generated question, and
    ``similar_question_id`` the pre-existing approved/validation-passed
    question of the same topic it scored above threshold against. A soft flag
    only -- it never blocks or hides a question, it just gives the review
    queue something to point at (see MILESTONES.md "Dedup is a soft flag").
    A new table needs no ``.db`` reset (ADR-008).
    """

    __tablename__ = "question_similarity_flags"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True
    )
    similar_question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True
    )
    score: Mapped[float] = mapped_column(Float)
    #: The embedding model the comparison was made in, so a later model swap
    #: is detectable rather than silently mixing vector spaces.
    model: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    similar_question: Mapped[QuestionRow] = relationship(
        foreign_keys=[similar_question_id], lazy="selectin"
    )


class QuestionEmbeddingRow(Base):
    """A cached embedding of one question's duplicate-check text (ADR-063 point 6).

    Derived, like ``section_embeddings``: rebuilt on demand by
    :class:`app.retrieval.duplicates.QuestionEmbeddingStore`. ``text_hash`` is the SHA-256 of
    the *normalised* check text (prompt + code + options), so an edited question is re-embedded
    and an exact duplicate is found without any embedding call.
    """

    __tablename__ = "question_embeddings"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), unique=True, index=True
    )
    model: Mapped[str] = mapped_column(String(128))
    dim: Mapped[int] = mapped_column(Integer)
    #: Raw little-endian float32 bytes (numpy ``tobytes``); ``dim`` floats long.
    vector: Mapped[bytes] = mapped_column(LargeBinary)
    text_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class QuestionEvaluationRow(TimestampMixin, Base):
    """One pedagogical evaluation of a question, retained forever (ADR-030).

    ``questions.pedagogical_eval_json`` holds only the *current* evaluation, so
    re-judging a question used to overwrite what the judge said the first time.
    This table is the append-only history behind that single value: every
    evaluation ever recorded, whichever run produced it.

    The four denormalised columns (``judge_model``, ``rubric_version``,
    ``eval_status``, ``gate``) are plain strings rather than mapped enums
    because their vocabularies belong to :mod:`app.evaluation`, which
    persistence must not import (ADR-026). They are copies of values inside
    ``evaluation``, kept so a run can be summarised without decoding every blob.
    """

    __tablename__ = "question_evaluations"
    __table_args__ = (
        # One evaluation per question per run. This is what makes re-polling a
        # completed batch a no-op instead of a second set of history rows.
        UniqueConstraint("run_id", "question_id", name="uq_question_evaluations_run_question"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True
    )
    #: The full evaluation, in the shape :mod:`app.evaluation` writes and reads.
    evaluation: Mapped[dict | None] = mapped_column(
        "evaluation_json", JsonObject, default=None, nullable=True
    )

    judge_model: Mapped[str | None] = mapped_column(String(200), default=None)
    rubric_version: Mapped[str | None] = mapped_column(String(50), default=None)
    eval_status: Mapped[str | None] = mapped_column(String(32), default=None)
    #: The derived gate, or ``None`` when too few metrics answered to derive one.
    gate: Mapped[str | None] = mapped_column(String(32), default=None)

    #: Groups the evaluations produced together, whether by one generation call
    #: or by one bulk re-run. Indexed because ingest and status both read by it.
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    trigger: Mapped[EvaluationTrigger] = mapped_column(
        StrEnumType(EvaluationTrigger, 32), default=EvaluationTrigger.GENERATION
    )
    #: Results of the professor's custom rule judges (:class:`CustomJudgeRow`), one entry
    #: per rule in the shape of ``app.evaluation.custom.CustomJudgeResult``. Kept apart from
    #: ``evaluation`` because custom rules are not ``JudgeMetricId`` metrics. Empty for
    #: evaluations recorded before custom judges existed.
    custom_results: Mapped[list[dict]] = mapped_column(
        "custom_results_json", JsonList, default=list, nullable=True
    )

    question: Mapped[QuestionRow] = relationship(back_populates="evaluations")


class JudgeTrustCounterRow(Base):
    """Atomic eligible-question sequence per versioned course/taxonomy/style scope."""

    __tablename__ = "judge_trust_counters"
    scope_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    eligible_count: Mapped[int] = mapped_column(Integer, default=0)


class JudgeBatchRunRow(TimestampMixin, Base):
    """One bulk judge re-run over the question bank (ADR-030).

    A run is the professor-facing unit; the provider may hold it as several
    jobs, because a bank larger than the per-job cap is split at submission.
    ``provider_batch_ids`` is therefore a list rather than the single id the
    provider returns per job -- polling has to ask about all of them before the
    run itself can be called complete.
    """

    __tablename__ = "judge_batch_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    #: The course whose questions it re-judges; ``None`` for a run submitted without one.
    course_id: Mapped[int | None] = mapped_column(
        ForeignKey("courses.id"), default=None, index=True
    )
    provider_batch_ids: Mapped[list[str]] = mapped_column(
        "provider_batch_ids_json", JsonList, default=list, nullable=True
    )

    status: Mapped[JudgeBatchStatus] = mapped_column(
        StrEnumType(JudgeBatchStatus, 32), default=JudgeBatchStatus.SUBMITTED
    )
    model: Mapped[str] = mapped_column(String(200), default="")
    rubric_version: Mapped[str] = mapped_column(String(50), default="")

    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    question_count: Mapped[int] = mapped_column(Integer, default=0)
    completed_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)

    #: Why a run failed or expired, in the professor's terms. Never a credential.
    error_detail: Mapped[str | None] = mapped_column(Text, default=None)


class ProfessorReviewRow(TimestampMixin, Base):
    """Append-only professor verdict on a question."""

    __tablename__ = "professor_reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"))
    decision: Mapped[ReviewDecision] = mapped_column(StrEnumType(ReviewDecision, 16))
    reasons: Mapped[list[RejectionReason]] = mapped_column(
        "reasons_json", EnumList(RejectionReason), default=list, nullable=True
    )
    comment: Mapped[str | None] = mapped_column(Text, default=None)
    edited_prompt: Mapped[str | None] = mapped_column(Text, default=None)
    edited_reference_solution: Mapped[str | None] = mapped_column(Text, default=None)
    edited_tests: Mapped[str | None] = mapped_column(Text, default=None)
    #: The figure as the professor left it, when the edit changed it (ADR-080).
    edited_figure: Mapped[dict | None] = mapped_column(
        "edited_figure_json", JsonObject, default=None
    )
    changed_fields: Mapped[list[str]] = mapped_column(
        "changed_fields_json", JsonList, default=list, nullable=True
    )
    professor_id: Mapped[int | None] = mapped_column(Integer, default=None)
    reviewed_generator_name: Mapped[str | None] = mapped_column(String(200), default=None)
    reviewed_generator_version: Mapped[str | None] = mapped_column(String(50), default=None)
    #: The difficulty the professor says the question really is. ``NULL`` when the review
    #: carried no correction (every review before question setup existed); otherwise the
    #: difficulty judge is at fault iff its verdict differs from this.
    corrected_difficulty: Mapped[Difficulty | None] = mapped_column(
        StrEnumType(Difficulty, 16), default=None
    )
    #: Explicit professor classification. NULL means it was not confirmed;
    #: historical empty lists also carry no observation.
    corrected_subtopic_ids: Mapped[list[int] | None] = mapped_column(
        "corrected_subtopic_ids_json", _NullableReviewIds, default=None, nullable=True
    )

    question: Mapped[QuestionRow] = relationship(back_populates="reviews")
    #: The episode this review left in memory (ADR-063). Deleted with the review: SQLite
    #: enforces no ``ondelete``, so the ORM cascade is what removes it.
    episode: Mapped[MemoryEpisodeRow | None] = relationship(
        back_populates="review", cascade="all, delete-orphan", uselist=False
    )


class QuestionSetVersionRow(TimestampMixin, Base):
    """A frozen list of approved questions, named and dated (ADR-036).

    An adaptive training run must be reproducible: two students following the
    same link have to be answering the same bank, and afterwards it must be
    possible to say what a cohort was actually asked. The question bank itself
    grows continuously, so the unit that a training run points at is a snapshot
    of it, not the bank.

    Nothing here is ever updated. There is no edit path and no repository method
    that writes to an existing row -- a set that could change is not a snapshot,
    and a link into a changing set answers no question about what was served.
    Correcting a set means creating the next one.
    """

    __tablename__ = "question_set_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(200))
    #: The taxonomy the members were tagged against. Coverage is meaningless
    #: without it: a count per subtopic needs to know whose subtopics.
    curriculum_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("curriculum_versions.id", ondelete="SET NULL"), default=None
    )
    notes: Mapped[str | None] = mapped_column(Text, default=None)
    #: How many questions were members at creation, frozen. Compared against the
    #: live member count so a set that lost a row to a deleted question reads as
    #: damaged rather than as a smaller set that was always this size.
    question_count: Mapped[int] = mapped_column(Integer, default=0)

    members: Mapped[list[QuestionSetMemberRow]] = relationship(
        back_populates="set_version",
        cascade="all, delete-orphan",
        order_by="QuestionSetMemberRow.question_id",
    )
    aliases: Mapped[list[QuestionSetAliasRow]] = relationship(
        back_populates="set_version",
        cascade="save-update, merge",
    )


class QuestionSetMemberRow(Base):
    """One question's membership of one frozen set.

    Deleting the set deletes its memberships. Deleting a *question* also removes
    its membership, which is why :attr:`QuestionSetVersionRow.question_count`
    records the original size: the loss stays visible instead of rewriting
    history silently.
    """

    __tablename__ = "question_set_members"
    __table_args__ = (
        UniqueConstraint("set_version_id", "question_id", name="uq_question_set_members_pair"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    set_version_id: Mapped[int] = mapped_column(
        ForeignKey("question_set_versions.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True
    )

    set_version: Mapped[QuestionSetVersionRow] = relationship(back_populates="members")


class QuestionSetAliasRow(TimestampMixin, Base):
    """A stable classroom name that points at one frozen snapshot.

    The alias may move to a newer snapshot over time, but the snapshots
    themselves remain immutable. This lets one user-facing classroom link track
    "the current prod bank" without rewriting history for sessions already
    pinned to an earlier set id.
    """

    __tablename__ = "question_set_aliases"

    id: Mapped[int] = mapped_column(primary_key=True)
    alias: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    set_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("question_set_versions.id", ondelete="SET NULL"), default=None, index=True
    )

    set_version: Mapped[QuestionSetVersionRow | None] = relationship(back_populates="aliases")


class TypeInstructionRow(TimestampMixin, Base):
    """The generation instruction for one question type, learned from reviews.

    Personalization lives here rather than in a block appended to the prompt
    (ADR-033). One row per subject and :class:`~app.domain.enums.QuestionType`, holding the
    text that occupies the type-specific slot the shipped one-liner used to fill.

    ``rules`` is the accumulated list the rewriter edits; ``instruction`` is the
    rendered text actually sent. Keeping both is what lets a rule earned in one
    round survive the next: rewriting the whole instruction from scratch each
    time silently dropped earlier lessons.
    """

    __tablename__ = "type_instructions"
    __table_args__ = (
        UniqueConstraint("subject", "question_type", name="uq_type_instructions_subject_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    #: The subject preset this instruction was learned for. A rule a Python course
    #: earned must never reach a Physics course, so the row is per (subject, type).
    subject: Mapped[str] = mapped_column(
        String(50), default=LEGACY_SUBJECT, server_default=LEGACY_SUBJECT
    )
    question_type: Mapped[QuestionType] = mapped_column(StrEnumType(QuestionType, 32), index=True)
    instruction: Mapped[str] = mapped_column(Text)
    #: One entry per learned rule: ``{"rule": str, "review_ids": [int]}``.
    rules: Mapped[list[dict]] = mapped_column("rules_json", JsonList, default=list, nullable=True)
    #: How many reviews the current text was derived from, so a stale instruction
    #: is visible without re-reading every review.
    review_count: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class ReviewOutcomeRow(TimestampMixin, Base):
    """What the judge and the professor said, recorded when the review lands.

    The dataset (ADR-037). One row per review, written at submit time and never
    updated.

    This is deliberately *not* derivable from the live tables. A bulk re-judge
    overwrites ``questions.pedagogical_eval`` (ADR-030), so recomputing the cell
    afterwards would pair yesterday's review with today's judge and silently
    restate history. The row freezes both sides as they stood, together with the
    ``rubric_version`` that produced the gate, which is what makes it usable as
    training or check evidence for a judge repair.

    ``attributed_metrics`` names the individual judges at fault: those that
    passed the question while the professor objected (a ``MISSED`` cell), or
    those that failed it while the professor did not (``FALSE_ALARM``). It is
    empty when no single judge accounts for the disagreement -- an unattributable
    miss is recorded as unattributed rather than blamed on the nearest judge.
    """

    __tablename__ = "review_outcomes"

    id: Mapped[int] = mapped_column(primary_key=True)
    #: Unique: an append-only review gets exactly one outcome. A second row for
    #: the same review would double-count that question in any dataset built here.
    review_id: Mapped[int] = mapped_column(
        ForeignKey("professor_reviews.id", ondelete="CASCADE"), unique=True, index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True
    )
    question_type: Mapped[QuestionType | None] = mapped_column(
        StrEnumType(QuestionType, 32), default=None, index=True
    )

    cell: Mapped[QuadrantCell] = mapped_column(StrEnumType(QuadrantCell, 32), index=True)
    judge: Mapped[CalibrationLabel] = mapped_column(StrEnumType(CalibrationLabel, 16))
    professor: Mapped[CalibrationLabel] = mapped_column(StrEnumType(CalibrationLabel, 16))

    #: The judge version that produced the gate, frozen. Two rows with different
    #: values describe two different judges and must not be pooled into one rate.
    rubric_version: Mapped[str | None] = mapped_column(String(50), default=None)
    judge_model: Mapped[str | None] = mapped_column(String(200), default=None)

    attributed_metrics: Mapped[list[JudgeMetricId]] = mapped_column(
        "attributed_metrics_json", EnumList(JudgeMetricId), default=list, nullable=True
    )
    #: Copied from :func:`app.calibration.is_held_out` at write time so a reader
    #: filtering the dataset states the rule rather than re-deriving it.
    held_out: Mapped[bool] = mapped_column(Boolean, default=False)

    #: What each attributed judge said while getting this question wrong, keyed
    #: by metric. Snapshotted here because it is the evidence a judge repair
    #: reads (ADR-039), and the live evaluation it came from can be overwritten
    #: by a bulk re-judge before anyone gets round to the repair.
    judge_rationales: Mapped[dict] = mapped_column(
        "judge_rationales_json", JsonObject, default=dict, nullable=True
    )

    #: Whether the confirmed-bad cell triggered a type-instruction refresh, and
    #: what happened. A failed refresh is recorded, never silent: the review is
    #: kept either way, so without this the professor could not tell that the
    #: lesson from this review has not reached the generator yet.
    instruction_refreshed: Mapped[bool] = mapped_column(Boolean, default=False)
    refresh_error: Mapped[str | None] = mapped_column(Text, default=None)
    #: The judges relearned because this review disagreed with them (ADR-039).
    judges_refreshed: Mapped[list[JudgeMetricId]] = mapped_column(
        "judges_refreshed_json", EnumList(JudgeMetricId), default=list, nullable=True
    )
    #: The round whose lesson run learned from this review (ADR-063). ``NULL`` means the
    #: lesson is still pending; ``0`` marks reviews learned on submit, before lesson runs.
    #: Not a foreign key: deleting a round must not make its reviews pending again.
    lessons_round_id: Mapped[int | None] = mapped_column(Integer, default=None, index=True)

    review: Mapped[ProfessorReviewRow] = relationship()
    question: Mapped[QuestionRow] = relationship()


class MemoryEpisodeRow(TimestampMixin, Base):
    """One reviewed question as memory keeps it: the episode (ADR-063 point 3, ADR-064).

    Written when the professor's verdict lands and frozen there: the text the professor saw
    (for an edit, their version, with the generated one kept), where the question claimed to
    sit, the verdict with its reasons and comment, the professor's corrections, and what
    every judge said about the question at that moment. The generator retrieves episodes as
    examples (:mod:`app.retrieval.examples`); the judges will read the same rows (m11).

    ``source`` says what produced the verdict: ``review``, ``retry``, ``audit`` (m9), or
    ``borderline`` (m10). ``review_id`` may be ``NULL`` for audit and borderline rows.
    Scoped by ``subject``, the course's personal key
    (:attr:`app.subjects.SubjectProfile.personal_key`), so one professor's or subject's
    memory never reaches another's.
    """

    __tablename__ = "memory_episodes"

    id: Mapped[int] = mapped_column(primary_key=True)
    #: One episode per review; deleting the review deletes it.
    review_id: Mapped[int | None] = mapped_column(
        ForeignKey("professor_reviews.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        default=None,
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True
    )
    source: Mapped[str] = mapped_column(String(16), default="review")
    subject: Mapped[str] = mapped_column(String(100), index=True)
    question_type: Mapped[QuestionType | None] = mapped_column(
        StrEnumType(QuestionType, 32), default=None, index=True
    )
    #: Where the question claimed to sit when it was reviewed (before any correction).
    topic_id: Mapped[int | None] = mapped_column(Integer, default=None)
    subtopic_ids: Mapped[list[int]] = mapped_column(
        "subtopic_ids_json", JsonList, default=list, nullable=True
    )
    difficulty: Mapped[Difficulty] = mapped_column(StrEnumType(Difficulty, 16))
    #: Prompt, code and options as reviewed (:func:`app.retrieval.duplicates.embed_text`);
    #: for an edit, the professor's version.
    text: Mapped[str] = mapped_column(Text)
    #: For an edit, the generated text the professor rewrote; otherwise ``NULL``.
    original_text: Mapped[str | None] = mapped_column(Text, default=None)
    decision: Mapped[ReviewDecision] = mapped_column(StrEnumType(ReviewDecision, 16))
    reasons: Mapped[list[RejectionReason]] = mapped_column(
        "reasons_json", EnumList(RejectionReason), default=list, nullable=True
    )
    comment: Mapped[str | None] = mapped_column(Text, default=None)
    corrected_difficulty: Mapped[Difficulty | None] = mapped_column(
        StrEnumType(Difficulty, 16), default=None
    )
    corrected_subtopic_ids: Mapped[list[int] | None] = mapped_column(
        "corrected_subtopic_ids_json", _NullableReviewIds, default=None, nullable=True
    )
    #: Every judge's answer at review time, keyed by metric id:
    #: ``{"passed", "status", "rationale", "issue_codes", "proposed_difficulty",
    #: "proposed_subtopic_ids"}``. Empty when the question was never judged.
    judge_verdicts: Mapped[dict] = mapped_column(
        "judge_verdicts_json", JsonObject, default=dict, nullable=True
    )
    rubric_version: Mapped[str | None] = mapped_column(String(50), default=None)

    review: Mapped[ProfessorReviewRow | None] = relationship(back_populates="episode")

    @property
    def effective_difficulty(self) -> Difficulty:
        """The professor's difficulty when they corrected it, else the reviewed one."""
        return self.corrected_difficulty or self.difficulty

    @property
    def effective_subtopic_ids(self) -> list[int]:
        """The professor's subtopics when they corrected them, else the reviewed ones."""
        return list(self.corrected_subtopic_ids or self.subtopic_ids or [])


class MemoryGuidelineRow(TimestampMixin, Base):
    """One learned guideline: semantic memory (ADR-063 points 3-4, ADR-064).

    A short rule distilled from reviews, owned by a ``target``: ``generator:<question type>``
    (m5), later ``judge:<metric>`` (m11). The lesson run edits these rows with operations
    (add, merge, support, retire) -- the list is never rewritten -- so ``review_ids`` is the
    evidence each one has accumulated. Only ``ACTIVE`` rows are sent; a row is active with at
    least two distinct supporting reviews or ``confirmed_by_professor``. Scoped by
    ``subject``, the course's personal key, like episodes.
    """

    __tablename__ = "memory_guidelines"

    id: Mapped[int] = mapped_column(primary_key=True)
    target: Mapped[str] = mapped_column(String(64), index=True)
    subject: Mapped[str] = mapped_column(String(100), index=True)
    text: Mapped[str] = mapped_column(Text)
    #: The distinct reviews that support this guideline.
    review_ids: Mapped[list[int]] = mapped_column(
        "review_ids_json", JsonList, default=list, nullable=True
    )
    status: Mapped[GuidelineStatus] = mapped_column(
        StrEnumType(GuidelineStatus, 16), default=GuidelineStatus.PENDING, index=True
    )
    confirmed_by_professor: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Why it was refused or retired ("merged into 12", "deleted by the professor", ...).
    note: Mapped[str | None] = mapped_column(Text, default=None)
    #: The rounds whose lesson run created it and last changed it (``NULL``: migrated or
    #: changed outside a round).
    created_round_id: Mapped[int | None] = mapped_column(Integer, default=None)
    updated_round_id: Mapped[int | None] = mapped_column(Integer, default=None)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class SubtopicFacetRow(TimestampMixin, Base):
    """The facets of one subtopic: the distinct things a question about it can assess (m7).

    Listed once by a model call and reused by every later round, so two targets of a cell
    can be told to assess different things, and a cell whose facets are all covered is
    known to be saturated without another call.
    """

    __tablename__ = "subtopic_facets"

    id: Mapped[int] = mapped_column(primary_key=True)
    subtopic_id: Mapped[int] = mapped_column(
        ForeignKey("subtopics.id", ondelete="CASCADE"), unique=True, index=True
    )
    facets: Mapped[list[str]] = mapped_column("facets_json", JsonList, default=list)
    model: Mapped[str | None] = mapped_column(String(200), default=None)


class JudgePromptRow(TimestampMixin, Base):
    """A professor-edited system prompt for one metric judge (ADR-038).

    Absent means the shipped prompt in :mod:`app.evaluation.prompts` is in force.
    A row overrides it.

    ``revision`` counts how often *this* judge was edited. It does not identify
    the judge: the rubric version is a fingerprint of the prompts in force
    (:func:`app.evaluation.judge_prompts.effective_rubric_version`), because a
    counter cannot tell two different prompt sets apart when both have been
    edited the same number of times -- and a reverted judge must not inherit the
    version of the edit it undid.
    """

    __tablename__ = "judge_prompts"
    __table_args__ = (
        UniqueConstraint("subject", "metric", name="uq_judge_prompts_subject_metric"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    #: The subject preset this judge was edited for: one per (subject, metric), so an
    #: edit made for one subject's questions never judges another subject's.
    subject: Mapped[str] = mapped_column(
        String(50), default=LEGACY_SUBJECT, server_default=LEGACY_SUBJECT
    )
    metric: Mapped[JudgeMetricId] = mapped_column(StrEnumType(JudgeMetricId, 32), index=True)
    system_prompt: Mapped[str] = mapped_column(Text)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    #: Why the professor changed it. Not required, but it is the only record of
    #: the reasoning behind a judge that now behaves differently.
    note: Mapped[str | None] = mapped_column(Text, default=None)

    #: Rules learned from disagreements and rendered onto the shipped prompt
    #: (ADR-039), one entry per rule: ``{"rule": str, "question_ids": [int]}``.
    #: Empty for a prompt the professor typed by hand.
    rules: Mapped[list[dict]] = mapped_column("rules_json", JsonList, default=list, nullable=True)
    #: How many disagreements the current rules were learned from, so a stale
    #: judge is visible without re-counting the dataset.
    evidence_count: Mapped[int] = mapped_column(Integer, default=0)
    #: True when a model wrote this text, false when the professor typed it.
    learned: Mapped[bool] = mapped_column(Boolean, default=False)

    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class JudgeMemorySnapshotRow(TimestampMixin, Base):
    """Frozen judge guidelines for one subject at one moment (ADR-064, m11).

    A round uses one snapshot throughout. A candidate is promoted only if held-out
    agreement does not drop and the known-bad pass rate does not rise.
    """

    __tablename__ = "judge_memory_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject: Mapped[str] = mapped_column(String(50), index=True)
    #: ``{metric: [guideline texts]}`` at freeze time.
    guidelines: Mapped[dict] = mapped_column("guidelines_json", JsonObject, default=dict)
    promoted: Mapped[bool] = mapped_column(Boolean, default=False)


class QuestionSetupRow(TimestampMixin, Base):
    """A professor-approved question setup for one taxonomy (docs/QUESTION_SETUP_PLAN.md).

    Saved when the professor approves the setup modal: which library styles may be used for
    each subtopic, and how many approved questions each subtopic x difficulty cell should
    reach. Append-only: saving again writes a new row, and the newest row for a curriculum
    version is its current setup.

    ``approved_styles`` maps a subtopic id (as a string -- JSON object keys are strings) to
    the style ids approved for it: ``{"12": ["py.trace_output", "py.fix_bug"]}``.
    ``cell_targets`` holds one entry per cell:
    ``{"subtopic_id": int, "difficulty": "easy"|"medium"|"hard", "target": int}``.
    """

    __tablename__ = "question_setups"

    id: Mapped[int] = mapped_column(primary_key=True)
    curriculum_version_id: Mapped[int] = mapped_column(
        ForeignKey("curriculum_versions.id", ondelete="CASCADE"), index=True
    )
    approved_styles: Mapped[dict] = mapped_column(
        "approved_styles_json", JsonObject, default=dict, nullable=True
    )
    cell_targets: Mapped[list[dict]] = mapped_column(
        "cell_targets_json", JsonList, default=list, nullable=True
    )

    rounds: Mapped[list[GenerationRoundRow]] = relationship(
        back_populates="setup",
        cascade="all, delete-orphan",
        order_by="GenerationRoundRow.number",
    )


class GenerationRoundRow(TimestampMixin, Base):
    """One background batch of generated questions for a setup (default 10).

    ``start_round`` / ``next_round`` (``app.generation.rounds``) create the row ``QUEUED``
    with its ``targets`` chosen; ``run_round`` moves it through ``RUNNING`` to ``DONE`` or
    ``FAILED`` and keeps the counters current so the client can poll progress.

    ``targets`` holds one entry per question to generate:
    ``{"subtopic_id": int, "difficulty": str, "style_id": str}``. ``produced`` counts stored
    questions, ``dropped`` the targets abandoned after the last retry (never stored).
    ``skipped`` counts hard targets the lesson cannot support: one judge call, no drafts,
    and not a drop. ``skip_reason`` is that judge's reason.
    """

    __tablename__ = "generation_rounds"
    __table_args__ = (
        UniqueConstraint("setup_id", "number", name="uq_generation_rounds_setup_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    setup_id: Mapped[int] = mapped_column(
        ForeignKey("question_setups.id", ondelete="CASCADE"), index=True
    )
    #: 1 for the round the setup approval starts, then 2, 3, ... per "Generate next round".
    number: Mapped[int] = mapped_column(Integer)
    status: Mapped[RoundStatus] = mapped_column(
        StrEnumType(RoundStatus, 16), default=RoundStatus.QUEUED
    )
    targets: Mapped[list[dict]] = mapped_column(
        "targets_json", JsonList, default=list, nullable=True
    )
    requested: Mapped[int] = mapped_column(Integer, default=0)
    produced: Mapped[int] = mapped_column(Integer, default=0)
    dropped: Mapped[int] = mapped_column(Integer, default=0)
    #: Hard targets the lesson cannot support, and targets of a cell found saturated while
    #: the round ran (m7). Not stored, and not a drop.
    skipped: Mapped[int] = mapped_column(Integer, default=0)
    #: Why those hard targets were skipped, in the judge's words.
    skip_reason: Mapped[str | None] = mapped_column(Text, default=None)
    #: Reviews the round's lesson run learned from before it generated (ADR-063).
    lessons_applied: Mapped[int] = mapped_column(Integer, default=0)
    #: Why some of those lessons were not learned. The round generates regardless.
    lessons_error: Mapped[str | None] = mapped_column(Text, default=None)
    #: What the drift check saw in this round's questions (answer position, option count,
    #: stem length); ``NULL`` when nothing looked off (ADR-063 point 4).
    drift_warning: Mapped[str | None] = mapped_column(Text, default=None)
    #: Stored questions whose first attempt passed every check (m6); out of ``produced`` +
    #: ``dropped``. ``NULL`` for rounds generated before it was counted.
    first_attempt_passed: Mapped[int | None] = mapped_column(Integer, default=None)
    #: Cells left out because every facet of their subtopic is covered (m7), e.g.
    #: "While loops (medium)"; ``NULL`` when none.
    saturated: Mapped[str | None] = mapped_column(Text, default=None)
    #: Why the round failed, in the professor's terms. Never a credential.
    error: Mapped[str | None] = mapped_column(Text, default=None)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    #: When the professor asked it to stop (Jobs panel). ``run_round`` stops before its next
    #: target and ends the round ``FAILED``; a set value makes that failure a cancellation.
    cancel_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    #: Judge memory this round froze (ADR-064, m11). ``NULL`` for rounds before snapshots.
    judge_snapshot_id: Mapped[int | None] = mapped_column(
        ForeignKey("judge_memory_snapshots.id", ondelete="SET NULL"), default=None
    )

    setup: Mapped[QuestionSetupRow] = relationship(back_populates="rounds")


class LiveQuestionJobRow(TimestampMixin, Base):
    """One question generated on demand for a student with nothing left to answer.

    ``app.generation.live`` creates the row ``QUEUED`` for the cell the adaptive engine
    wanted (``subtopic_id`` at ``requested_difficulty``) and runs it in the background with
    the setup's aligned generator. ``difficulty`` is what was actually generated: a hard
    cell the lesson cannot support is generated at medium instead. ``DONE`` carries the
    stored ``question_id``; ``attempt_id`` is set once that question is served, so a job
    is served at most once. ``FAILED`` carries ``error`` in the student's terms.
    """

    __tablename__ = "live_question_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    training_session_id: Mapped[int] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="CASCADE"), index=True
    )
    setup_id: Mapped[int | None] = mapped_column(
        ForeignKey("question_setups.id", ondelete="SET NULL"), default=None
    )
    subtopic_id: Mapped[int | None] = mapped_column(
        ForeignKey("subtopics.id", ondelete="SET NULL"), default=None
    )
    requested_difficulty: Mapped[Difficulty] = mapped_column(
        StrEnumType(Difficulty, 16), default=Difficulty.EASY
    )
    difficulty: Mapped[Difficulty] = mapped_column(
        StrEnumType(Difficulty, 16), default=Difficulty.EASY
    )
    style_id: Mapped[str | None] = mapped_column(String(100), default=None)
    #: The topic mastery the engine read when it asked for this cell.
    mastery: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[RoundStatus] = mapped_column(
        StrEnumType(RoundStatus, 16), default=RoundStatus.QUEUED
    )
    question_id: Mapped[int | None] = mapped_column(
        ForeignKey("questions.id", ondelete="SET NULL"), default=None
    )
    attempt_id: Mapped[int | None] = mapped_column(
        ForeignKey("student_attempts.id", ondelete="SET NULL"), default=None
    )
    error: Mapped[str | None] = mapped_column(Text, default=None)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class BackgroundJobRow(TimestampMixin, Base):
    """One long professor action run in the background: bulk generation or a coverage fill.

    ``app.jobs`` creates the row ``QUEUED`` with the validated ``request``, and its runner moves
    it through ``RUNNING`` to ``DONE`` (``result`` holds what the old blocking response
    returned) or ``FAILED`` (``error``). ``done`` / ``total`` count questions as they commit,
    so the Jobs panel can show progress. Question rounds and judge re-runs are jobs too, but
    keep their own tables (``generation_rounds``, ``judge_batch_runs``).
    """

    __tablename__ = "background_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    #: The course it was started in; ``None`` for a request made without one.
    course_id: Mapped[int | None] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), default=None, index=True
    )
    kind: Mapped[JobKind] = mapped_column(StrEnumType(JobKind, 32))
    title: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[RoundStatus] = mapped_column(
        StrEnumType(RoundStatus, 16), default=RoundStatus.QUEUED
    )
    total: Mapped[int] = mapped_column(Integer, default=0)
    done: Mapped[int] = mapped_column(Integer, default=0)
    #: Groups the questions this job made, as ``questions?run_id=`` filters them.
    run_id: Mapped[str | None] = mapped_column(String(64), default=None)
    request: Mapped[dict] = mapped_column("request_json", JsonObject, default=dict, nullable=True)
    result: Mapped[dict | None] = mapped_column(
        "result_json", JsonObject, default=None, nullable=True
    )
    #: Why the job failed, in the professor's terms. Never a credential.
    error: Mapped[str | None] = mapped_column(Text, default=None)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    #: When the professor asked it to stop. The runner stops before its next question and
    #: ends the job ``FAILED``; a set value is what makes that failure a cancellation.
    cancel_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )


class CustomJudgeRow(TimestampMixin, Base):
    """A professor-written rule every generated question of a taxonomy must pass.

    Kept out of ``JudgeMetricId`` on purpose: stored evaluations and calibration depend on
    that enum, while these rules are per-course data. ``LLM`` rules are one yes/no model call
    each; ``PATTERN`` rules check ``pattern`` (a regex) against the question's code.
    Results are stored on ``QuestionEvaluationRow.custom_results``.
    """

    __tablename__ = "custom_judges"

    id: Mapped[int] = mapped_column(primary_key=True)
    curriculum_version_id: Mapped[int] = mapped_column(
        ForeignKey("curriculum_versions.id", ondelete="CASCADE"), index=True
    )
    #: The rule in the professor's words, e.g. "Never use global variables".
    rule_text: Mapped[str] = mapped_column(Text)
    kind: Mapped[CustomJudgeKind] = mapped_column(
        StrEnumType(CustomJudgeKind, 16), default=CustomJudgeKind.LLM
    )
    #: Only for ``PATTERN`` rules; ``NULL`` for ``LLM`` ones.
    pattern: Mapped[str | None] = mapped_column(Text, default=None)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class CourseStyleRow(TimestampMixin, Base):
    """A professor's own question style, visible only in its course (Task 18).

    ``style`` is a ``QuestionStyle`` dump, validated and checked like a library file
    (``app/styles/checks.py``); export gives the same YAML a library contribution uses. Never
    deleted or renamed: questions and setups store ``style_id``, as they do library ids.
    """

    __tablename__ = "course_styles"
    __table_args__ = (
        UniqueConstraint("course_id", "style_id", name="uq_course_styles_course_id_style_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    style_id: Mapped[str] = mapped_column(String(100))
    style: Mapped[dict] = mapped_column("style_json", JsonObject)


class ExperimentalRecipeRow(TimestampMixin, Base):
    """A tutorial recipe made in the experimental recipe builder, kept in its course only.

    ``yaml`` is the recipe as written, validated as a ``TutorialRecipe`` on every save
    (``app/tutorials/experimental.py``). Once approved for a taxonomy it is served like a library
    recipe, so blocks do store its id; editing or deleting it hides those blocks.
    """

    __tablename__ = "experimental_recipes"
    __table_args__ = (
        UniqueConstraint(
            "course_id", "recipe_id", name="uq_experimental_recipes_course_id_recipe_id"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    recipe_id: Mapped[str] = mapped_column(String(100))
    yaml: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )


class AgentThreadRow(TimestampMixin, Base):
    """One conversation with the course assistant, kept so the professor can come back to it.

    ``messages`` are the chat's AG-UI messages as the panel last saved them. A thread is a
    scratch pad: what the professor approves in it is saved as the app's own rows by the
    agent's tools, never read back from here. ``id`` is the AG-UI thread id the panel chose.
    """

    __tablename__ = "agent_threads"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("user.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    messages: Mapped[list] = mapped_column("messages_json", JsonList, default=list)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )


class TutorialBlockRow(TimestampMixin, Base):
    """One generated tutorial block for a subtopic (Phase 5, Task 19).

    Made from a recipe (``recipes/<subject>/<id>.yaml``) at one guidance level. ``payload`` is
    the renderer's contract (``app/tutorials/renderers.py``). ``chunk_ids`` are the chunks the
    block was written from -- never empty, so every block can be traced to the book; there is
    no groundedness judge. ``set_version_id`` is set when the block is frozen with a question
    set (Phase 6). ``error`` says why a ``failed`` block failed.
    """

    __tablename__ = "tutorial_blocks"
    __table_args__ = (
        CheckConstraint("chunk_ids_json <> '[]'", name="ck_tutorial_blocks_chunk_ids"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    subtopic_id: Mapped[int] = mapped_column(
        ForeignKey("subtopics.id", ondelete="CASCADE"), index=True
    )
    recipe_id: Mapped[str] = mapped_column(String(100), index=True)
    guidance_level: Mapped[GuidanceLevel] = mapped_column(StrEnumType(GuidanceLevel, 16))
    renderer: Mapped[TutorialRenderer] = mapped_column(StrEnumType(TutorialRenderer, 16))
    payload: Mapped[dict] = mapped_column("payload_json", JsonObject)
    chunk_ids: Mapped[list[str]] = mapped_column("chunk_ids_json", JsonList)
    status: Mapped[TutorialBlockStatus] = mapped_column(
        StrEnumType(TutorialBlockStatus, 16), default=TutorialBlockStatus.DRAFT
    )
    error: Mapped[str | None] = mapped_column(Text, default=None)
    #: Provider and model that wrote the block (``StructuredLLMClient.description``).
    model: Mapped[str] = mapped_column(String(200), default="")
    set_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("question_set_versions.id", ondelete="SET NULL"), default=None, index=True
    )

    @validates("chunk_ids")
    def _needs_chunks(self, _key: str, chunk_ids: list[str] | None) -> list[str]:
        if not chunk_ids:
            raise ValueError("A tutorial block needs the chunk_ids it was written from.")
        return list(chunk_ids)


class TutorialBlockViewRow(TimestampMixin, Base):
    """One tutorial block shown to a student, and how their next answer went (Task 28).

    ``moment`` is ``before`` (pre-teaching, shown with the attempt it precedes) or ``after``
    (on the result card of ``attempt_id``). ``next_correct`` is filled by the student's next
    answer in the same subtopic of the run -- for a ``before`` view, the attempt itself -- and
    stays ``None`` until then. Per-recipe stats are read from these rows.
    """

    __tablename__ = "tutorial_block_views"
    __table_args__ = (
        UniqueConstraint("attempt_id", "block_id", "moment", name="uq_tutorial_block_views_shown"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("student_attempts.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[int] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="CASCADE"), index=True
    )
    block_id: Mapped[int] = mapped_column(ForeignKey("tutorial_blocks.id", ondelete="CASCADE"))
    recipe_id: Mapped[str] = mapped_column(String(100), index=True)
    subtopic_id: Mapped[int] = mapped_column(Integer)
    moment: Mapped[str] = mapped_column(String(8))
    next_correct: Mapped[bool | None] = mapped_column(Boolean, default=None)


class TutorialRecipeDecisionRow(TimestampMixin, Base):
    """The professor's approval of one recipe for one taxonomy (Phase 6, Task 24).

    Approving or rejecting a recipe sets the status of its blocks in the taxonomy's question
    bank; a block generated later starts with the decision already made.
    """

    __tablename__ = "tutorial_recipe_decisions"
    __table_args__ = (
        UniqueConstraint(
            "curriculum_version_id", "recipe_id", name="uq_tutorial_recipe_decisions_pair"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    curriculum_version_id: Mapped[int] = mapped_column(
        ForeignKey("curriculum_versions.id", ondelete="CASCADE"), index=True
    )
    recipe_id: Mapped[str] = mapped_column(String(100))
    approved: Mapped[bool] = mapped_column(Boolean)


class StudentRow(TimestampMixin, Base):
    """A learner the adaptive engine tracks.

    There is no authentication in this application, so a student is a named row
    a professor creates and picks from a list. ``display_name`` is unique because
    that list is the only way to tell two students apart; a cohort containing two
    identical names has to distinguish them, since an ambiguous picker would
    attach one learner's mastery to the other.

    ``resume_token`` is minted once, here, and handed to the browser that
    enrolled the learner. It is what lets that browser come back to the join link
    and land in its existing training session instead of colliding on the unique
    name. It is never rotated and never shown on a professor-facing view.

    ``email`` is collected at enrolment so the professor has a way to reach a
    learner. It is required at the API boundary (a validated address on
    ``CreateStudentRequest``), like the non-blank ``display_name`` rule, and left
    with an empty default here so internal callers and older rows stay valid.
    """

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(320), default="")
    resume_token: Mapped[str] = mapped_column(
        String(43), unique=True, index=True, default=_new_resume_token
    )
    #: Header mode: the gateway user this learner belongs to (ADR-106). Not unique: a user's
    #: study learner is separate from their ordinary classroom one.
    external_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True, default=None)


class StudentTopicMasteryRow(Base):
    """One topic's BKT state for one student.

    Created on first touch with :attr:`BKTParameters.p_init`, never seeded in
    bulk (ADR-041). A topic added to the curriculum after a student began is
    therefore ordinary rather than a special case, and a student who has answered
    nothing owns no rows at all.
    """

    __tablename__ = "student_topic_mastery"
    __table_args__ = (
        UniqueConstraint("student_id", "topic_id", name="uq_student_topic_mastery_pair"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id", ondelete="CASCADE"), index=True)

    #: P(the student knows this topic). Drives the difficulty band.
    p_known: Mapped[float] = mapped_column(Float, default=DEFAULT_BKT_PARAMETERS.p_init)
    #: How many scores have moved this value, so a confident-looking mastery
    #: built from one answer is distinguishable from one built from twenty.
    observations: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class StudentSubtopicWeaknessRow(Base):
    """One subtopic's weakness for one student -- the roulette weight.

    Created on first touch at :data:`INITIAL_SUBTOPIC_WEAKNESS`, halfway to the maximum
    (ADR-096): a wrong answer raises it above untouched subtopics, a right one lowers it. It is
    floored rather than allowed to reach zero (ADR-041): a zero weight would
    remove the subtopic from selection permanently.
    """

    __tablename__ = "student_subtopic_weakness"
    __table_args__ = (
        UniqueConstraint("student_id", "subtopic_id", name="uq_student_subtopic_weakness_pair"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    subtopic_id: Mapped[int] = mapped_column(
        ForeignKey("subtopics.id", ondelete="CASCADE"), index=True
    )

    weakness: Mapped[float] = mapped_column(Float, default=INITIAL_SUBTOPIC_WEAKNESS)
    observations: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class TrainingSessionRow(TimestampMixin, Base):
    """One student's run against one frozen question set (ADR-036).

    The set is pinned at creation rather than resolved per question, so a run
    stays answerable afterwards: what a student was asked cannot be restated by a
    bank that has grown since.

    ``set_version_id`` is nullable only so that deleting a set leaves the record
    of what students did standing. A session that lost its set reads as damaged
    -- the engine refuses to serve from it -- rather than falling back to the
    live bank, which would be a different experiment wearing the same id.

    ``rng_seed`` makes the roulette reproducible. Each draw uses
    ``Random(f"{rng_seed}:{ordinal}")``, so a run can be replayed exactly without
    storing generator state between requests.
    """

    __tablename__ = "training_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    set_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("question_set_versions.id", ondelete="SET NULL"), default=None, index=True
    )
    rng_seed: Mapped[int] = mapped_column(Integer, default=0)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    #: A focused run (ADR-085): every question comes from this topic's subtopics, weighted by
    #: weakness as usual, and the run ends after ``question_limit`` questions. ``None`` is auto
    #: mode, the whole syllabus in order.
    focus_topic_id: Mapped[int | None] = mapped_column(
        ForeignKey("topics.id", ondelete="SET NULL"), default=None
    )
    question_limit: Mapped[int | None] = mapped_column(Integer, default=None)

    student: Mapped[StudentRow] = relationship()
    attempts: Mapped[list[StudentAttemptRow]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="StudentAttemptRow.ordinal",
    )


class StudentAttemptRow(TimestampMixin, Base):
    """One question served to one student, and what happened to it.

    A row is written when the question is *served*, not when it is answered, so
    a question the engine handed out is never lost if the student walks away.
    ``score is None`` is precisely "served, not yet answered".

    ``subtopic_id`` records the subtopic the roulette drew. It is not derivable
    afterwards: a question may carry three subtopics, and which one was being
    exercised is what the draw decided.

    ``requested_difficulty`` and ``served_difficulty`` differ exactly when the
    cell was empty and the engine relaxed difficulty (ADR-041). Storing both is
    what makes an adaptive-looking run auditable -- otherwise a bank with gaps
    reads as a bank that chose those difficulties deliberately.
    """

    __tablename__ = "student_attempts"
    __table_args__ = (
        UniqueConstraint("session_id", "ordinal", name="uq_student_attempts_session_ordinal"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="CASCADE"), index=True
    )
    #: Denormalized from the session so "everything this student has answered"
    #: is one indexed query rather than a join across every session they own.
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True
    )
    #: Position within the session, from 1. Also the roulette draw counter.
    ordinal: Mapped[int] = mapped_column(Integer, default=1)

    subtopic_id: Mapped[int | None] = mapped_column(
        ForeignKey("subtopics.id", ondelete="SET NULL"), default=None, index=True
    )
    requested_difficulty: Mapped[Difficulty] = mapped_column(
        StrEnumType(Difficulty, 16), default=Difficulty.EASY
    )
    served_difficulty: Mapped[Difficulty] = mapped_column(
        StrEnumType(Difficulty, 16), default=Difficulty.EASY
    )

    #: The topic's mastery immediately before and after this score, so a progress
    #: page can show movement without replaying every attempt through the model.
    mastery_before: Mapped[float | None] = mapped_column(Float, default=None)
    mastery_after: Mapped[float | None] = mapped_column(Float, default=None)

    #: What the student submitted, verbatim. Text because it is source code for
    #: an executable type and an option index for a discrete one.
    answer: Mapped[str | None] = mapped_column(Text, default=None)
    score: Mapped[float | None] = mapped_column(Float, default=None)
    #: Populated only for executable types, where the score is a test fraction.
    #: Kept beside the score so 60 is distinguishable as 3/5 rather than 6/10.
    passed_tests: Mapped[int | None] = mapped_column(Integer, default=None)
    total_tests: Mapped[int | None] = mapped_column(Integer, default=None)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    #: The copy of a computed-figure question this attempt was served and is scored against
    #: (ADR-080). ``None`` for every other question.
    variant_id: Mapped[int | None] = mapped_column(
        ForeignKey("question_variants.id", ondelete="SET NULL"), default=None
    )

    session: Mapped[TrainingSessionRow] = relationship(back_populates="attempts")
    question: Mapped[QuestionRow] = relationship()


class QuizRow(TimestampMixin, Base):
    """A static quiz over one approved syllabus: fixed questions, fixed feedback (ADR-084).

    Separate from the adaptive classroom: students open it by the course's quiz link, pick a
    subtopic and answer its questions in order. Nothing is selected, generated or tutored live.
    ``status`` is ``draft`` (professor only) or ``published`` (on the student quiz link).
    """

    __tablename__ = "quizzes"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    curriculum_version_id: Mapped[int] = mapped_column(
        ForeignKey("curriculum_versions.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, default=None)
    status: Mapped[str] = mapped_column(String(16), default="draft")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    questions: Mapped[list[QuizQuestionRow]] = relationship(
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="QuizQuestionRow.id",
    )


class QuizQuestionRow(TimestampMixin, Base):
    """One question of a quiz, under one subtopic of the quiz's syllabus.

    Stored like a bank question (ADR-086): ``question_type`` and ``content`` are a validated
    draft of that type (answer key included), so the type's own student view, grader and
    review components serve it. ``prompt`` is the type's prompt column; ``explanation`` is the
    static feedback every student sees after answering.
    """

    __tablename__ = "quiz_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey("quizzes.id", ondelete="CASCADE"), index=True)
    subtopic_id: Mapped[int] = mapped_column(
        ForeignKey("subtopics.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer, default=0)
    question_type: Mapped[str] = mapped_column(String(32))
    #: The registered blueprint (ADR-086) the question is; ``None`` for a legacy question
    #: type. A blueprint question stores its blueprint's compat type in ``question_type``.
    blueprint_id: Mapped[str | None] = mapped_column(String(64), default=None)
    prompt: Mapped[str] = mapped_column(Text)
    content: Mapped[dict] = mapped_column("content_json", JsonObject)
    #: Executable test cases as JSON text, for the types that have them.
    tests: Mapped[str | None] = mapped_column(Text, default=None)
    explanation: Mapped[str] = mapped_column(Text, default="")
    #: ``easy``, ``medium`` or ``hard`` as ``difficulty_bands`` defines them (ADR-093);
    #: ``None`` for a quiz whose questions are not levelled (pre/post-tests).
    difficulty: Mapped[str | None] = mapped_column(String(16), default=None)

    quiz: Mapped[QuizRow] = relationship(back_populates="questions")


class UserRow(SQLAlchemyBaseUserTableUUID, Base):
    """The Instructor Studio's one identity kind (see ``app/auth/``).

    Fields beyond ``id``/``email``/``hashed_password``/``is_active`` come from
    ``fastapi_users_db_sqlalchemy``. There is no role column: only professors
    log in here, and students never do (ADR-041's join-by-link flow stays
    anonymous). ``external_id`` is the gateway's Keycloak UUID in header mode (ADR-105): set
    by ``app.auth.grant_professor`` or once, on the first header login whose email matches.
    """

    external_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, unique=True, default=None)


class AccessTokenRow(SQLAlchemyBaseAccessTokenTableUUID, Base):
    """A live login session (the database auth strategy in ``app/auth/``).

    Deleting a row is what makes logout revoke immediately, unlike a bare JWT
    which would stay valid until it expired.
    """


class StudyParticipantRow(TimestampMixin, Base):
    """A student's account in one course's learning study (RQ1, ADR-090).

    Separate from :class:`UserRow` on purpose: a participant logging in must never reach the
    Instructor Studio. ``username`` and ``email`` are stored lowercased and are unique per
    course, so either one plus the password logs in. ``arm`` is drawn once at signup and never
    changes, whatever browser or device the participant comes back on. ``steps`` maps a study
    step (``consent``, ``pretest``, ``practice``, ``posttest``, ``survey``) to ``True`` once done.
    ``student_id`` is the classroom learner the adaptive arm trains as, enrolled on first use.
    """

    __tablename__ = "study_participants"
    __table_args__ = (
        UniqueConstraint("course_id", "username", name="uq_study_participants_course_username"),
        UniqueConstraint("course_id", "email", name="uq_study_participants_course_email"),
        UniqueConstraint(
            "course_id", "external_id", name="uq_study_participants_course_external_id"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True
    )
    #: The id the participant's Qualtrics responses carry (``P-`` and eight hex digits).
    code: Mapped[str] = mapped_column(String(16), unique=True)
    username: Mapped[str] = mapped_column(String(32))
    email: Mapped[str] = mapped_column(String(320))
    hashed_password: Mapped[str] = mapped_column(String(1024))
    arm: Mapped[str] = mapped_column(String(16))
    steps: Mapped[dict] = mapped_column("steps_json", JsonObject, default=dict)
    student_id: Mapped[int | None] = mapped_column(
        ForeignKey("students.id", ondelete="SET NULL"), default=None
    )
    #: The gateway's Keycloak UUID in header mode (ADR-105); ``None`` for a password signup
    #: until the same email first arrives through the gateway.
    external_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)
    #: What the participant asked to be called; header mode fills it from ``X-Auth-Name``.
    display_name: Mapped[str | None] = mapped_column(String(80), default=None)


class StudySessionRow(TimestampMixin, Base):
    """One participant login. Only the token's SHA-256 is stored; logout deletes the row."""

    __tablename__ = "study_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    participant_id: Mapped[int] = mapped_column(
        ForeignKey("study_participants.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class StudyPasswordResetRow(TimestampMixin, Base):
    """One emailed password-reset link (ADR-103). Only the token's SHA-256 is stored; using it,
    or asking for a newer one, deletes the row."""

    __tablename__ = "study_password_resets"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    participant_id: Mapped[int] = mapped_column(
        ForeignKey("study_participants.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class StudyResponseRow(TimestampMixin, Base):
    """One answer a study participant submitted on a study quiz (ADR-091).

    A participant answers each study question once: the pair is unique, and a second answer is
    not stored (the first one stands). ``phase`` is the study
    step the quiz serves (``pretest``, ``posttest`` or ``practice``). ``quiz_title`` and the
    question's type and subtopic are copied at answer time, so a quiz edited or deleted later
    does not change what was recorded. ``created_at`` is when the answer was submitted and
    ``shown_at`` when the question was put on screen (``None`` when the page did not report it).
    """

    __tablename__ = "study_responses"
    __table_args__ = (
        UniqueConstraint(
            "participant_id", "quiz_question_id", name="uq_study_responses_participant_question"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    participant_id: Mapped[int] = mapped_column(
        ForeignKey("study_participants.id", ondelete="CASCADE"), index=True
    )
    phase: Mapped[str] = mapped_column(String(16))
    quiz_id: Mapped[int | None] = mapped_column(
        ForeignKey("quizzes.id", ondelete="SET NULL"), default=None
    )
    quiz_title: Mapped[str] = mapped_column(String(200))
    quiz_question_id: Mapped[int | None] = mapped_column(
        ForeignKey("quiz_questions.id", ondelete="SET NULL"), default=None
    )
    subtopic_id: Mapped[int | None] = mapped_column(Integer, default=None)
    question_type: Mapped[str] = mapped_column(String(32))
    answer: Mapped[str] = mapped_column(Text)
    score: Mapped[float] = mapped_column(Float)
    correct: Mapped[bool] = mapped_column(Boolean)
    passed_tests: Mapped[int | None] = mapped_column(Integer, default=None)
    total_tests: Mapped[int | None] = mapped_column(Integer, default=None)
    shown_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    #: The question's difficulty when it was answered (ADR-093); ``None`` when not levelled.
    difficulty: Mapped[str | None] = mapped_column(String(16), default=None)

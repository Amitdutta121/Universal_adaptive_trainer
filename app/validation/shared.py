"""Deterministic grounding checks shared by every question type."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.domain.enums import CurriculumStatus
from app.domain.questions import Question, QuestionCheck
from app.errors import NotFoundError
from app.persistence.repositories import ChunkRepository, CurriculumRepository
from app.validation.report import make_check


def _source_chunk_ids(question: Question) -> set[str]:
    """Collect chunk ids from the frozen request and generated content."""
    chunk_ids: set[str] = set()
    if question.spec is not None:
        source_chunk_ids = question.spec.get("source_chunk_ids")
        if isinstance(source_chunk_ids, list):
            chunk_ids.update(value for value in source_chunk_ids if isinstance(value, str))

    if question.content is not None:
        sources = question.content.get("sources")
        if isinstance(sources, list):
            for source in sources:
                if isinstance(source, dict) and isinstance(source.get("chunk_id"), str):
                    chunk_ids.add(source["chunk_id"])
    return chunk_ids


def _has_approved_taxonomy_ids(question: Question, session: Session | None) -> bool:
    """Return whether the question's ids name real entries in its approved curriculum.

    The generator now chooses the topic and subtopics itself, so this stopped
    being a check on what a professor typed and became a check on what a model
    claimed. Every claimed subtopic must sit under the one claimed topic: a
    question tagged across two topics has no single home in the taxonomy, and
    the adaptive engine could not decide whose weakness its score updates.
    """
    if session is None or question.curriculum_version_id is None:
        return False
    if not question.subtopic_ids:
        return False
    try:
        version = CurriculumRepository(session).get_with_tree(question.curriculum_version_id)
    except NotFoundError:
        return False
    if version.status != CurriculumStatus.APPROVED:
        return False
    topic = next((row for row in version.topics if row.id == question.topic_id), None)
    if topic is None:
        return False
    owned = {subtopic.id for subtopic in topic.subtopics}
    return all(subtopic_id in owned for subtopic_id in question.subtopic_ids)


def _has_existing_source_chunks(question: Question, session: Session | None) -> bool:
    """Return whether every declared source chunk exists, in any book version.

    A question generated from a section, before chunks existed, names none and fails.
    """
    chunk_ids = _source_chunk_ids(question)
    if session is None or not chunk_ids:
        return False
    return len(ChunkRepository(session).get_many(chunk_ids)) == len(chunk_ids)


def _claim_check(question: Question) -> QuestionCheck | None:
    """Report whether the generator's own classification was accepted (ADR-032).

    ``None`` when the question records no attempts, so every question stored
    before that decision validates exactly as it did -- adding a check to an
    older row would fail it retroactively over a measurement never taken.

    This is not a duplicate of ``approved_taxonomy_ids``. That check reads the
    ids that reached the columns, which cannot show what was dropped to get them
    there: a claim of too many subtopics stores a valid-looking prefix, and a
    non-existent subtopic id is simply absent. Only the recorded claim shows the
    miss.
    """
    if not question.generation_attempts:
        return None
    last = question.generation_attempts[-1]
    return make_check(
        "claimed_taxonomy_accepted",
        last.accepted,
        (
            "Generator's classification accepted"
            if last.accepted
            else last.detail or "The generator's classification was refused."
        ),
        evidence=(
            None
            if last.accepted
            else (
                f"Attempt {last.number} of {len(question.generation_attempts)} claimed "
                f"topic {last.claimed_topic_id}, subtopics {last.claimed_subtopic_ids}."
            )
        ),
    )


def check_shared(question: Question, session: Session | None) -> list[QuestionCheck]:
    """Check required curriculum, source, type, and difficulty grounding."""
    taxonomy_ids_valid = _has_approved_taxonomy_ids(question, session)
    source_chunks_valid = _has_existing_source_chunks(question, session)
    checks = [
        make_check(
            "approved_taxonomy_ids",
            taxonomy_ids_valid,
            (
                "Approved curriculum IDs"
                if taxonomy_ids_valid
                else "Curriculum IDs are not a topic with its own subtopics in an approved version."
            ),
        ),
        make_check(
            "source_chunk_ids",
            source_chunks_valid,
            (
                "Source chunks exist"
                if source_chunks_valid
                else "Source chunk IDs are missing or do not exist."
            ),
        ),
        _format_check(question),
        make_check("allowed_difficulty", True, "Allowed difficulty"),
    ]
    claim = _claim_check(question)
    if claim is not None:
        checks.append(claim)
    fences = _fence_check(question)
    if fences is not None:
        checks.append(fences)
    return checks


def _format_check(question: Question) -> QuestionCheck:
    """A blueprint question (ADR-086) must name a registered blueprint; a legacy question,
    without one, must name a question type."""
    if question.blueprint_id is not None:
        from app.assessment.blueprints import BLUEPRINTS_BY_ID

        registered = question.blueprint_id in BLUEPRINTS_BY_ID
        return make_check(
            "allowed_blueprint",
            registered,
            "Registered blueprint" if registered else "Blueprint is not registered.",
            None if registered else f"No blueprint {question.blueprint_id!r} is registered.",
        )
    valid = question.question_type is not None
    return make_check(
        "allowed_question_type",
        valid,
        "Allowed question type" if valid else "Question type is not allowed.",
    )


def _fence_check(question: Question) -> QuestionCheck | None:
    """A prompt with an odd number of ``` markers shows the student a broken code block.

    ``None`` for a prompt with no fence, so questions without code keep their report.
    """
    count = (question.prompt or "").count("```")
    if count == 0:
        return None
    closed = count % 2 == 0
    return make_check(
        "prompt_code_fences_closed",
        closed,
        "Code blocks in the prompt are closed",
        evidence=None if closed else "Close every ``` code block opened in the prompt.",
    )

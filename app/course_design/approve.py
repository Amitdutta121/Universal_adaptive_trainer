"""Approve a whole course design in one step (ADR-078, ADR-081).

The professor approved the design as it was shown: the curriculum, and which styles and recipes
each subtopic uses. Approving it saves the curriculum exactly as designed, drafts and saves each
new recipe and each new question style from the name, summary and blueprint the professor saw
(one model call each, with the drafters' own repair retry), approves the design's recipes for the
new curriculum, and saves a question setup from the design's style assignments with default cell
targets. The first generation round starts in the background only when the course already has
enough imported material to ground questions; a short syllabus alone is not enough. A draft that
still fails its checks is reported, not saved; the rest of the design is saved.

No database transaction is held across a model call: each draft is read in a short session and
saved in its own, so a later draft sees the ids an earlier one took.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.course_design.design import CourseDesign, require_complete, subtopic_keys
from app.curriculum import TaxonomyImportService
from app.domain.enums import Difficulty
from app.errors import AdaptiveTrainerError, LLMRequestError
from app.generation import rounds
from app.jobs.queue import JobQueue
from app.llm.client import StructuredLLMClient
from app.persistence.models import QuestionSetupRow
from app.persistence.repositories import (
    BookRepository,
    ChunkRepository,
    CurriculumRepository,
    GenerationRoundRepository,
    QuestionSetupRepository,
)
from app.styles import drafting as style_drafting
from app.styles.library import DEFAULT_CELL_TARGET, add_course_style, styles_for
from app.styles.schema import CellTarget
from app.subjects import profile_for_course_id
from app.tutorials import experimental
from app.tutorials.approval import decide_recipe
from app.tutorials.generator import course_recipes

#: Characters of imported chunk text needed before approve starts writing questions. A short
#: syllabus usually falls under this; a textbook chapter or lecture slides usually clear it.
MIN_MATERIAL_CHARS = 12_000


class ApprovedItem(BaseModel):
    name: str
    #: The saved style's or recipe's id; ``None`` when a new one could not be made.
    id: str | None
    new: bool
    #: Why a new one was not saved.
    problem: str | None = None


class StyleDraft(BaseModel):
    """Kept for older chat messages that looked up drafts for ``save_style`` cards.

    New approvals save styles directly; ``style_drafts`` is always empty.
    """

    name: str
    style_id: str
    yaml: str
    style: dict[str, Any]


class ApprovedSubtopic(BaseModel):
    subtopic_id: int
    topic: str
    name: str
    #: Saved styles it uses.
    style_ids: list[str]
    #: Always empty after ADR-081; styles are saved on approve.
    pending_style_ids: list[str]
    recipe_ids: list[str]


class MaterialStatus(BaseModel):
    """Whether the course has enough imported text to ground the first questions."""

    book_count: int
    chunk_count: int
    character_count: int
    #: True when generation was (or can be) started from this material.
    ready: bool
    #: What to tell the professor when ``ready`` is false; ``None`` when ready.
    need: str | None = None


class ApprovedDesign(BaseModel):
    curriculum_version_id: int
    styles: list[ApprovedItem]
    #: Always empty after ADR-081; kept so older agent turns still parse.
    style_drafts: list[StyleDraft]
    recipes: list[ApprovedItem]
    #: Every subtopic with the saved styles and recipes it uses: the question setup's styles.
    subtopics: list[ApprovedSubtopic]
    #: The question setup saved from the design, when at least one style was activated.
    setup_id: int | None = None
    #: The first generation round started in the background, only when material was ready.
    generation_round_id: int | None = None
    material: MaterialStatus


def approve_design(
    design: CourseDesign,
    *,
    session_factory: Callable[[], Session],
    style_client: StructuredLLMClient,
    recipe_client: StructuredLLMClient,
    queue: JobQueue,
) -> ApprovedDesign:
    """Save ``design``'s curriculum, styles, recipes and question setup; start generation if ready.

    One model call per new style and per new recipe (plus their repair retries). Generation
    starts only when imported material clears :data:`MIN_MATERIAL_CHARS`.

    Raises:
        DomainRuleError and other app errors from saving the curriculum; nothing is saved then.
    """
    require_complete(design)
    assert design.style_use is not None and design.recipe_use is not None
    course_id = design.course_id
    styles: dict[str, ApprovedItem] = {}
    for style in design.styles:
        if style.existing_id is not None:
            styles[style.key] = ApprovedItem(name=style.name, id=style.existing_id, new=False)
            continue
        try:
            with session_factory() as session:
                profile = profile_for_course_id(session, course_id)
                draft = style_drafting.draft_style(
                    session,
                    profile,
                    style_client,
                    _style_description(style),
                    blueprint_id=style.blueprint_id,
                )
        except LLMRequestError as exc:
            # One style the provider could not draft is reported like a failed draft; the
            # rest of the design is still saved.
            styles[style.key] = ApprovedItem(
                name=style.name, id=None, new=True, problem=exc.detail or exc.message
            )
            continue
        problem = "; ".join(draft.problems) or None
        if problem is None and draft.style is None:
            problem = "the draft could not be read"
        style_id = None
        if problem is None:
            with session_factory() as session:
                profile = profile_for_course_id(session, course_id)
                if any(d.id == draft.style.id for d in styles.values() if d.id):
                    problem = f"its id {draft.style.id} is used by another new style"
                elif draft.style.id in {s.id for s in styles_for(session, profile)}:
                    problem = f"its id {draft.style.id} is already used by another style"
                else:
                    try:
                        saved = add_course_style(session, profile, draft.yaml)
                        style_id = saved.id
                    except AdaptiveTrainerError as exc:
                        problem = exc.detail or exc.message
        styles[style.key] = ApprovedItem(name=style.name, id=style_id, new=True, problem=problem)

    recipes: dict[str, ApprovedItem] = {}
    for recipe in design.recipes:
        if recipe.existing_id is not None:
            recipes[recipe.key] = ApprovedItem(name=recipe.name, id=recipe.existing_id, new=False)
            continue
        with session_factory() as session:
            subject = profile_for_course_id(session, course_id).storage_key
        draft = experimental.draft_recipe(
            recipe_client,
            subject,
            f"{recipe.name}: {recipe.summary} Tutorial form: {recipe.form}.",
        )
        problem = "; ".join(draft.problems) or None
        recipe_id = None
        if problem is None and draft.recipe is not None:
            with session_factory() as session:
                profile = profile_for_course_id(session, course_id)
                taken = {r.id for r in course_recipes(session, profile.storage_key, course_id)}
                if draft.recipe.id in taken:
                    problem = f"its id {draft.recipe.id} is already used by another recipe"
                else:
                    try:
                        experimental.save_recipe(session, profile, draft.yaml)
                        session.commit()
                        recipe_id = draft.recipe.id
                    except AdaptiveTrainerError as exc:
                        problem = exc.detail or exc.message
        recipes[recipe.key] = ApprovedItem(
            name=recipe.name, id=recipe_id, new=True, problem=problem
        )

    with session_factory() as session:
        version = TaxonomyImportService(session).import_upload(
            filename="taxonomy.json",
            data=design.curriculum.model_dump_json().encode("utf-8"),
            course_id=course_id,
        )
        for recipe_id in dict.fromkeys(r.id for r in recipes.values() if r.id):
            decide_recipe(
                session, curriculum_version_id=version.id, recipe_id=recipe_id, approved=True
            )
        session.commit()
        tree = CurriculumRepository(session).get_with_tree(version.id)
        saved = [s for topic in tree.topics for s in topic.subtopics]
        subtopics = []
        # The import keeps the document's order, so the n-th saved subtopic is the n-th key.
        for row, (key, topic, name) in zip(saved, subtopic_keys(design.curriculum), strict=True):
            style_keys, recipe_keys = design.style_use[key], design.recipe_use[key]
            subtopics.append(
                ApprovedSubtopic(
                    subtopic_id=row.id,
                    topic=topic,
                    name=name,
                    style_ids=[i for k in style_keys if (i := styles[k].id)],
                    pending_style_ids=[],
                    recipe_ids=[i for k in recipe_keys if (i := recipes[k].id)],
                )
            )
        version_id = version.id

    with session_factory() as session:
        material = _material_status(session, course_id)

    setup_id = None
    round_id = None
    if any(s.style_ids for s in subtopics):
        with session_factory() as session:
            existing = QuestionSetupRepository(session).current(version_id)
            setup_id = (
                existing.id
                if existing is not None
                else _save_setup(session, course_id, version_id, subtopics)
            )
            if material.ready and GenerationRoundRepository(session).latest(setup_id) is None:
                first = rounds.start_round(session, setup_id)
                session.commit()
                queue.submit(rounds.run_round, first.id)
                round_id = first.id
            else:
                session.commit()

    return ApprovedDesign(
        curriculum_version_id=version_id,
        styles=list(styles.values()),
        style_drafts=[],
        recipes=list(recipes.values()),
        subtopics=subtopics,
        setup_id=setup_id,
        generation_round_id=round_id,
        material=material,
    )


def _material_status(session: Session, course_id: int) -> MaterialStatus:
    """How much imported text the course has, and whether generation should start."""
    books = BookRepository(session).list_usable(course_id=course_id)
    chunks = ChunkRepository(session)
    texts = [c.text or "" for book in books for c in chunks.list_for_book(book.id)]
    characters = sum(len(text) for text in texts)
    ready = characters >= MIN_MATERIAL_CHARS
    if ready:
        need = None
    elif not books:
        need = (
            "Upload a textbook, lecture slides, or a video transcript so questions can be "
            "grounded in course material, or ask me to search the web for open readings. "
            "A syllabus alone is not enough."
        )
    else:
        need = (
            f"Only {characters:,} characters across {len(books)} item(s) "
            f"({len(texts)} chunk{'s' if len(texts) != 1 else ''}). Upload a textbook, more "
            "slides, or lecture video — or ask me to search the web for open readings. "
            "A short syllabus is not enough to write the first questions."
        )
    return MaterialStatus(
        book_count=len(books),
        chunk_count=len(texts),
        character_count=characters,
        ready=ready,
        need=need,
    )


def _save_setup(
    session: Session,
    course_id: int,
    version_id: int,
    subtopics: list[ApprovedSubtopic],
) -> int:
    """Save the design's style map as a question setup; does not start a round."""
    library = {
        style.id: style for style in styles_for(session, profile_for_course_id(session, course_id))
    }
    cell_targets: list[CellTarget] = []
    for row in subtopics:
        if not row.style_ids:
            continue
        for difficulty in Difficulty:
            covers = any(
                sid in library and difficulty in library[sid].difficulty_range
                for sid in row.style_ids
            )
            if not covers:
                continue
            cell_targets.append(
                CellTarget(
                    subtopic_id=row.subtopic_id,
                    difficulty=difficulty,
                    target=DEFAULT_CELL_TARGET,
                )
            )
    setup = QuestionSetupRepository(session).add(
        QuestionSetupRow(
            curriculum_version_id=version_id,
            approved_styles={
                str(row.subtopic_id): list(dict.fromkeys(row.style_ids))
                for row in subtopics
                if row.style_ids
            },
            cell_targets=[cell.model_dump(mode="json") for cell in cell_targets],
        )
    )
    session.flush()
    return setup.id


def _style_description(style) -> str:
    return f"{style.name}: {style.summary} Blueprint: {style.blueprint_id}."

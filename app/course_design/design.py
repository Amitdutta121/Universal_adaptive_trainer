"""A course design built step by step by the chat agent, and revised by chat (ADR-078).

A design is what a professor approves before anything is saved: the curriculum, a small set of
question styles (how students are checked) and tutorial recipes (how they are taught), and which
of those each subtopic uses. The chat agent is the planner. It reads the material, sets the
subject, and calls one tool per step, each a function here:

- :func:`design_curriculum` starts the design (or redrafts its curriculum), inside the app's
  boundary (:func:`app.curriculum.drafting.draft_taxonomy`);
- :func:`suggest_styles` and :func:`suggest_recipes` each plan their part for that curriculum:
  as few items as it needs, existing ones reused where they fit, new ones only where several
  subtopics need them, and which ones every subtopic uses. The agent runs them side by side.

Each plan is checked in code, not trusted: unknown ids are treated as new, a style must use a
registered blueprint the course allows (ADR-086, ADR-077) and a recipe a renderer it has, unused
items are dropped, and
every subtopic ends with at least one style and one recipe. A reused item is shown under a name
in this course's terms, with the name it was written under kept beside it.

A design is kept (in this process, for a while) under one id that every step updates, so a
change re-runs only the step it is about. Nothing is written to the database.
"""

from __future__ import annotations

import threading
import time
import uuid
from collections import Counter
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.assessment.blueprints import BLUEPRINTS_BY_ID
from app.curriculum.capabilities import capabilities_text
from app.curriculum.drafting import DraftBrief, draft_taxonomy
from app.curriculum.taxonomy_schema import TaxonomyDocument
from app.domain.enums import TutorialRenderer
from app.errors import DomainRuleError, NotFoundError
from app.llm.client import StructuredLLMClient, get_structured_client
from app.styles.library import allowed_blueprint_ids, styles_for
from app.subjects import SubjectProfile
from app.tutorials.clips import course_has_video
from app.tutorials.generator import course_recipes
from app.tutorials.renderers import RENDERER_GUIDE

#: How long a proposed design can be revised or approved.
DESIGN_TTL_SECONDS = 4 * 60 * 60
#: Per subtopic, at most this many styles and recipes are kept from a plan.
MAX_STYLES_PER_SUBTOPIC = 3
MAX_RECIPES_PER_SUBTOPIC = 2

# -- What the plan may reuse ---------------------------------------------------------------------


@dataclass(frozen=True)
class ExistingItem:
    id: str
    name: str
    #: A blueprint id for a style, a renderer value for a recipe.
    kind: str
    summary: str


@dataclass(frozen=True)
class DesignCatalogue:
    """The course's existing styles and recipes, read once before any model call."""

    styles: tuple[ExistingItem, ...] = ()
    recipes: tuple[ExistingItem, ...] = ()
    #: Whether the course has a playable lecture video; without one no video_clip is offered.
    has_video: bool = True
    #: The blueprints a style may use: the course's, offerable in this install. ``None`` means
    #: every offerable blueprint (a catalogue built without a course).
    allowed_blueprints: tuple[str, ...] | None = None


def _blueprints(catalogue: DesignCatalogue) -> list[str]:
    """The blueprint ids a plan may use for this course, in catalog order."""
    from app.assessment.blueprints import offerable_blueprints

    offerable = [blueprint.id for blueprint in offerable_blueprints()]
    if catalogue.allowed_blueprints is None:
        return offerable
    chosen = set(catalogue.allowed_blueprints)
    return [blueprint_id for blueprint_id in offerable if blueprint_id in chosen]


def _forms(catalogue: DesignCatalogue) -> list[TutorialRenderer]:
    """The tutorial forms a plan may use for this course."""
    return [
        renderer
        for renderer in TutorialRenderer
        if catalogue.has_video or renderer is not TutorialRenderer.VIDEO_CLIP
    ]


def design_catalogue(session: Session, profile: SubjectProfile) -> DesignCatalogue:
    """The course's reusable styles and recipes, and its blueprints.

    Only blueprint styles of an allowed blueprint can be reused: a legacy style (a question
    type, no blueprint) is never offered, so every style a new design uses is a blueprint.
    """
    allowed = allowed_blueprint_ids(profile)
    styles = tuple(
        ExistingItem(s.id, s.name, s.blueprint_id, s.summary)
        for s in styles_for(session, profile)
        if s.blueprint_id is not None and s.blueprint_id in allowed
    )
    recipes = tuple(
        ExistingItem(r.id, r.name, r.renderer.value, r.summary)
        for r in course_recipes(session, profile.storage_key, profile.course_id)
    )
    return DesignCatalogue(
        styles=styles,
        recipes=recipes,
        has_video=course_has_video(session, profile.course_id),
        allowed_blueprints=tuple(allowed),
    )


# -- The design ----------------------------------------------------------------------------------


class DesignStyle(BaseModel):
    key: str
    #: Set when an existing style is reused; ``None`` for one to draft on approval.
    existing_id: str | None = None
    #: The name in this course's terms.
    name: str
    #: The reused style's own name, when it was written for another course.
    original_name: str | None = None
    #: The registered blueprint (``app.assessment.blueprints``) its questions are.
    blueprint_id: str
    #: What the student does and what it checks, in the course's terms. For a new style, the
    #: description it will be drafted from.
    summary: str


class DesignRecipe(BaseModel):
    key: str
    existing_id: str | None = None
    name: str
    original_name: str | None = None
    #: A ``TutorialRenderer`` value.
    form: str
    summary: str


class CourseDesign(BaseModel):
    id: str
    course_id: int | None
    brief: DraftBrief
    curriculum: TaxonomyDocument
    out_of_scope: list[str] = Field(default_factory=list)
    styles: list[DesignStyle] = Field(default_factory=list)
    recipes: list[DesignRecipe] = Field(default_factory=list)
    #: ``"T<topic>.S<subtopic>"`` (1-based, in curriculum order) -> the style keys it uses;
    #: ``None`` until styles are suggested for the current curriculum.
    style_use: dict[str, list[str]] | None = None
    #: The same for recipe keys.
    recipe_use: dict[str, list[str]] | None = None
    #: What the last style plan proposed but the checks left out, and why (replaced each run).
    style_dropped: list[str] = Field(default_factory=list)
    #: The same for the last recipe plan.
    recipe_dropped: list[str] = Field(default_factory=list)


def subtopic_keys(curriculum: TaxonomyDocument) -> list[tuple[str, str, str]]:
    """``(key, topic name, subtopic name)`` for every subtopic, in order."""
    return [
        (f"T{t}.S{s}", topic.name, sub.name)
        for t, topic in enumerate(curriculum.topics, start=1)
        for s, sub in enumerate(topic.subtopics, start=1)
    ]


# -- The style and recipe planners ---------------------------------------------------------------


class _PlanStyle(BaseModel):
    key: str = Field(description="Short key you choose, e.g. s1; used in assignments.")
    existing_id: str | None = Field(
        default=None, description="An existing style's id when reusing it; null for a new one."
    )
    name: str = Field(
        description="Short name in this course's terms, as its instructor would say it, even "
        "for a reused style."
    )
    blueprint_id: str = Field(description="One blueprint id from the list given.")
    summary: str = Field(
        description="One sentence: what the student does and what it checks, and what the "
        "stimulus shows when the blueprint has one."
    )


class _StyleAssignment(BaseModel):
    subtopic: str = Field(description="The subtopic key, e.g. T2.S1.")
    styles: list[str] = Field(description="1 to 3 style keys, most fitting first.")


class _StylePlan(BaseModel):
    reasoning: str = Field(
        description="Briefly, before the lists: the kinds of thinking the course asks of "
        "students, and which few styles check them."
    )
    styles: list[_PlanStyle]
    assignments: list[_StyleAssignment]


class _PlanRecipe(BaseModel):
    key: str = Field(description="Short key you choose, e.g. r1; used in assignments.")
    existing_id: str | None = None
    name: str = Field(description="Short name in this course's terms, even for a reused recipe.")
    form: str = Field(description="One tutorial form id from the list given.")
    summary: str = Field(description="One sentence: what the student sees.")


class _RecipeAssignment(BaseModel):
    subtopic: str = Field(description="The subtopic key, e.g. T2.S1.")
    recipes: list[str] = Field(description="1 or 2 recipe keys, most fitting first.")


class _RecipePlan(BaseModel):
    reasoning: str = Field(
        description="Briefly, before the lists: what students need to see to learn this "
        "course, and which few recipes show it."
    )
    recipes: list[_PlanRecipe]
    assignments: list[_RecipeAssignment]


_SHARED = """\
A generator later writes many questions per style and one tutorial block per recipe for every
subtopic that uses it, from the course's reading material.

Balance is the job:
- Use as few as the course needs; each one should serve several subtopics.
- Reuse an existing one whenever its own wording truly fits this course's subject; never reuse
  one written for a different subject. Give a reused one a name in this course's terms.
- Make a new one only when several subtopics need it, or one subtopic cannot be served
  otherwise. Write it in the course's own terms, not generic quiz wording.
- Stay inside the boundary you are given: only the ids listed.

"""

STYLE_SYSTEM = f"""\
You plan how a course's subtopics are checked in an adaptive training app. A question style is a
reusable way of asking about a subtopic, built on exactly one blueprint: a fixed pairing of what
the student reads (none, code, diagram, chart, table or a drawn figure), how they answer, and how
the answer is verified.
{_SHARED}Size:
- A typical course needs about 3 to 7 styles, a small one fewer. Every subtopic gets 1 to
  3, together reaching from easy recall to harder reasoning where the subtopic allows: what a
  student of this subject does (trace, compute, choose, predict, spot the error).
Choosing blueprints:
- Prefer the blueprint whose verification proves the most. Programmatic blueprints compute
  every key from fresh data with a program: choose them for a procedure or calculation that can
  be re-run on new inputs (conversions, counts, a run of an algorithm on a generated input).
  Choose a direct blueprint when one well-written question is the point (a concept, a design
  choice, a misconception).
- The stimulus follows the material: a table for rows of data, a trace, a lookup or a truth
  table; a diagram for a structure, graph, tree, flow or states; a chart for numbers plotted
  over categories or a trend; a drawn figure (svg) only for a plot or drawing that a diagram,
  chart or table cannot show. Definitions, facts and terms need no stimulus.
- For code: a code trace blueprint when the answer is what the program prints, since running
  it proves the key; code analysis when the question is about behaviour, cost or design rather
  than output. Only Python is run; other languages appear as pseudocode or concepts.
- Select all that apply when several independent statements are true; order the steps when
  the answer is the sequence of a procedure, algorithm or protocol.
- Use only the blueprint ids listed, and say in the summary what the stimulus shows.
"""

RECIPE_SYSTEM = f"""\
You plan how a course's subtopics are taught in an adaptive training app. A tutorial recipe is a
reusable way of teaching a subtopic, built on one tutorial form.
{_SHARED}Size:
- A typical course needs about 2 to 5 recipes. Every subtopic gets 1 or 2. Pick the form
  that shows the idea best: a diagram for a process or structure, an interactive page for something
  students should step through, a chart for numbers, a written explanation otherwise.
"""


def _curriculum_lines(curriculum: TaxonomyDocument) -> str:
    lines = []
    for t, topic in enumerate(curriculum.topics, start=1):
        lines.append(topic.name)
        for s, sub in enumerate(topic.subtopics, start=1):
            detail = f": {sub.description}" if sub.description else ""
            lines.append(f"  T{t}.S{s} {sub.name}{detail}")
    return "\n".join(lines)


def _existing(items: tuple[ExistingItem, ...]) -> str:
    return "\n".join(f"- {i.id} ({i.kind}): {i.name}. {i.summary}" for i in items) or "(none)"


def _blueprint_lines(allowed: list[str]) -> str:
    """The blueprints a style may use, with when to use each and what is verified."""
    lines = []
    for blueprint_id in allowed:
        bp = BLUEPRINTS_BY_ID[blueprint_id]
        lines.append(
            f"- {bp.id} [{bp.group}; {bp.stimulus} -> {bp.response}; {bp.mode}]: {bp.label}. "
            f"Use for: {bp.when_to_use} Verified: {bp.verified_by}"
        )
    return "\n".join(lines)


def _plan_prompt(
    kind: Literal["styles", "recipes"],
    brief: DraftBrief,
    curriculum: TaxonomyDocument,
    catalogue: DesignCatalogue,
    previous: CourseDesign | None,
    change: str,
) -> str:
    parts = [
        capabilities_text(),
        f"# Course\n{brief.title}\n{brief.description}".strip(),
    ]
    if brief.audience.strip():
        parts.append(f"# Audience\n{brief.audience.strip()}")
    if kind == "styles":
        parts += [
            f"# Blueprint ids this course allows\n{_blueprint_lines(_blueprints(catalogue))}",
            f"# Existing styles (reuse by id when they fit)\n{_existing(catalogue.styles)}",
        ]
    else:
        forms = "\n".join(
            f"- {renderer.value}: {RENDERER_GUIDE[renderer]}" for renderer in _forms(catalogue)
        )
        parts += [
            f"# Tutorial form ids\n{forms}",
            f"# Existing recipes (reuse by id when they fit)\n{_existing(catalogue.recipes)}",
        ]
    parts.append(f"# Curriculum (subtopic keys)\n{_curriculum_lines(curriculum)}")
    if previous is not None:
        use = previous.style_use if kind == "styles" else previous.recipe_use
        current = {
            kind: [item.model_dump() for item in getattr(previous, kind)],
            "assignments": use or "(none: the curriculum changed; assign again)",
        }
        parts.append(
            f"# Current {kind}\nRevise them. Keep what the change does not touch, with the same "
            "keys and names. Subtopic keys may have moved if the curriculum changed; match by "
            f"name.\n{current}"
        )
        parts.append(f"# Change requested\n{change.strip() or 'Improve it.'}")
    return "\n\n".join(parts)


def _fill(chosen: dict[str, list[str]], keys: list[str]) -> dict[str, list[str]]:
    """Every subtopic with at least one item: one the plan left empty gets the most used."""
    use = Counter(k for ks in chosen.values() for k in ks)
    top = (use.most_common(1) or [(keys[0], 0)])[0][0]
    return {subtopic: ks or [top] for subtopic, ks in chosen.items()}


def _assign(
    given: dict[str, list[str]],
    curriculum: TaxonomyDocument,
    names: dict[str, str],
    limit: int,
    noun: str,
) -> tuple[dict[str, list[str]], set[str], list[str]]:
    """Which kept items each subtopic uses, the items in use, and what was cut and why.

    ``names`` maps the plan's kept keys to names. A subtopic keeps at most ``limit`` items in
    the plan's order; one left with none gets the most used (:func:`_fill`).
    """
    cut: Counter[str] = Counter()
    chosen: dict[str, list[str]] = {}
    for key, _topic, _name in subtopic_keys(curriculum):
        wanted = [k for k in dict.fromkeys(given.get(key, [])) if k in names]
        chosen[key] = wanted[:limit]
        cut.update(wanted[limit:])
    chosen = _fill(chosen, list(names))
    used = {k for ks in chosen.values() for k in ks}
    notes = []
    for key, name in names.items():
        at_limit = (
            f"{cut[key]} subtopic(s) that already had the limit of {limit} {noun}s"
            if cut[key]
            else ""
        )
        if key not in used:
            why = f"cut from {at_limit}" if at_limit else "the plan gave it to no subtopic"
            notes.append(f"{name}: not used by any subtopic ({why}), so it was left out.")
        elif at_limit:
            notes.append(f"{name}: kept, but left off {at_limit}.")
    return chosen, used, notes


def _valid_styles(
    raw: _StylePlan, curriculum: TaxonomyDocument, catalogue: DesignCatalogue
) -> tuple[list[DesignStyle], dict[str, list[str]], list[str]]:
    """The plan's usable styles, which ones each subtopic uses, and what was dropped and why.

    The blueprint boundary is enforced here, in code (ADR-077, ADR-086): a new style whose
    ``blueprint_id`` is not registered, or not one the course allows, is dropped with a note.
    """
    allowed = _blueprints(catalogue)
    existing = {item.id: item for item in catalogue.styles}
    styles: dict[str, DesignStyle] = {}
    dropped: list[str] = []
    for item in raw.styles:
        key = item.key.strip()
        label = item.name.strip() or key or "A style"
        if not key or key in styles:
            dropped.append(f"{label}: {'listed twice' if key else 'no key'}, so it was left out.")
            continue
        known = existing.get(item.existing_id or "")
        if known is not None:
            name = item.name.strip() or known.name
            styles[key] = DesignStyle(
                key=key, existing_id=known.id, name=name,
                original_name=known.name if name != known.name else None,
                blueprint_id=known.kind, summary=item.summary.strip() or known.summary,
            )  # fmt: skip
        elif not item.name.strip():
            dropped.append(f"Style {key}: no name, so it was left out.")
        elif (blueprint_id := item.blueprint_id.strip()) not in BLUEPRINTS_BY_ID:
            dropped.append(
                f"{label}: blueprint {item.blueprint_id!r} is not a registered blueprint "
                f"(one of: {', '.join(allowed)}), so it was left out."
            )
        elif blueprint_id not in allowed:
            dropped.append(
                f"{label}: blueprint {blueprint_id!r} is not enabled for this course "
                f"(one of: {', '.join(allowed)}), so it was left out."
            )
        else:
            styles[key] = DesignStyle(
                key=key, name=item.name.strip(), blueprint_id=blueprint_id,
                summary=item.summary.strip(),
            )  # fmt: skip
    if not styles:
        raise DomainRuleError("The plan had no usable question style. Ask for the design again.")
    given = {a.subtopic.strip(): a.styles for a in raw.assignments}
    chosen, used, notes = _assign(
        given, curriculum, {k: s.name for k, s in styles.items()}, MAX_STYLES_PER_SUBTOPIC,
        "style",
    )  # fmt: skip
    return [s for k, s in styles.items() if k in used], chosen, dropped + notes


def _valid_recipes(
    raw: _RecipePlan, curriculum: TaxonomyDocument, catalogue: DesignCatalogue
) -> tuple[list[DesignRecipe], dict[str, list[str]], list[str]]:
    """The plan's usable recipes, which ones each subtopic uses, and what was dropped and why."""
    forms = {renderer.value for renderer in _forms(catalogue)}
    existing = {item.id: item for item in catalogue.recipes}
    recipes: dict[str, DesignRecipe] = {}
    dropped: list[str] = []
    for item in raw.recipes:
        key = item.key.strip()
        label = item.name.strip() or key or "A recipe"
        if not key or key in recipes:
            dropped.append(f"{label}: {'listed twice' if key else 'no key'}, so it was left out.")
            continue
        known = existing.get(item.existing_id or "")
        if known is not None:
            name = item.name.strip() or known.name
            recipes[key] = DesignRecipe(
                key=key, existing_id=known.id, name=name,
                original_name=known.name if name != known.name else None,
                form=known.kind, summary=item.summary.strip() or known.summary,
            )  # fmt: skip
        elif not item.name.strip():
            dropped.append(f"Recipe {key}: no name, so it was left out.")
        elif item.form not in forms:
            dropped.append(
                f"{label}: form {item.form!r} is not one the app can render "
                f"(one of: {', '.join(sorted(forms))}), so it was left out."
            )
        else:
            recipes[key] = DesignRecipe(
                key=key, name=item.name.strip(), form=item.form, summary=item.summary.strip()
            )
    if not recipes:
        raise DomainRuleError("The plan had no usable tutorial recipe. Ask for the design again.")
    given = {a.subtopic.strip(): a.recipes for a in raw.assignments}
    chosen, used, notes = _assign(
        given, curriculum, {k: r.name for k, r in recipes.items()}, MAX_RECIPES_PER_SUBTOPIC,
        "recipe",
    )  # fmt: skip
    return [r for k, r in recipes.items() if k in used], chosen, dropped + notes


def _plan_styles(llm, brief, curriculum, catalogue, previous, change):
    raw = llm.complete_structured(
        system=STYLE_SYSTEM,
        prompt=_plan_prompt("styles", brief, curriculum, catalogue, previous, change),
        response_model=_StylePlan,
    )
    return _valid_styles(raw, curriculum, catalogue)


def _plan_recipes(llm, brief, curriculum, catalogue, previous, change):
    raw = llm.complete_structured(
        system=RECIPE_SYSTEM,
        prompt=_plan_prompt("recipes", brief, curriculum, catalogue, previous, change),
        response_model=_RecipePlan,
    )
    return _valid_recipes(raw, curriculum, catalogue)


# -- Keeping designs between chat turns ----------------------------------------------------------


@dataclass
class _Store:
    designs: dict[str, tuple[float, CourseDesign]] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)


_store = _Store()


def _keep(design: CourseDesign) -> None:
    now = time.monotonic()
    with _store.lock:
        expired = [k for k, (at, _) in _store.designs.items() if now - at > DESIGN_TTL_SECONDS]
        for key in expired:
            del _store.designs[key]
        _store.designs[design.id] = (now, design)


def get_design(design_id: str, course_id: int | None) -> CourseDesign:
    """A design proposed in this course, while it can still be revised or approved."""
    with _store.lock:
        kept = _store.designs.get(design_id)
    if kept is None or kept[1].course_id != course_id:
        raise NotFoundError(
            "That design has expired or belongs to another course. Start it again with "
            "design_curriculum."
        )
    return kept[1]


def _update(base: CourseDesign, **fields) -> CourseDesign:
    """``base``'s design with ``fields`` replaced, unless its curriculum changed meanwhile.

    The style and recipe suggesters may run at the same time on one design; each writes only
    its own fields onto the design as it is now, so neither loses the other's work.
    """
    with _store.lock:
        current = _store.designs[base.id][1]
        if current.curriculum != base.curriculum:
            raise DomainRuleError(
                "The curriculum changed while this was being planned. Suggest again."
            )
        updated = current.model_copy(update=fields)
        _store.designs[base.id] = (time.monotonic(), updated)
    return updated


# -- The steps: each one a tool the chat agent calls ----------------------------------------------


def design_curriculum(
    *,
    course_id: int | None,
    brief: DraftBrief | None = None,
    design: CourseDesign | None = None,
    change: str = "",
    draft_client: StructuredLLMClient | None = None,
) -> CourseDesign:
    """Start a design from ``brief``, or redraft ``design``'s curriculum by ``change``.

    One model call. A redrafted curriculum keeps the design's styles and recipes but drops which
    subtopic uses them, so both must be suggested again. Writes nothing to the database.

    Raises:
        DomainRuleError: neither a brief nor a design.
    """
    if brief is None and design is None:
        raise DomainRuleError("Describe the course, or name the design to revise.")
    draft = draft_taxonomy(
        brief or design.brief,  # type: ignore[union-attr]
        client=draft_client,
        current=design.curriculum if design else None,
        change=change,
    )
    if design is None:
        new = CourseDesign(
            id=uuid.uuid4().hex[:12],
            course_id=course_id,
            brief=brief,
            curriculum=draft.document,
            out_of_scope=draft.out_of_scope,
        )
        _keep(new)
        return new
    with _store.lock:
        current = _store.designs[design.id][1]
        updated = current.model_copy(
            update={
                "curriculum": draft.document,
                "out_of_scope": draft.out_of_scope,
                "style_use": None,
                "recipe_use": None,
            }
        )
        _store.designs[design.id] = (time.monotonic(), updated)
    return updated


def suggest_styles(
    design: CourseDesign,
    catalogue: DesignCatalogue,
    *,
    change: str = "",
    client: StructuredLLMClient | None = None,
) -> CourseDesign:
    """Plan (or re-plan, by ``change``) the design's question styles. One model call."""
    styles, use, dropped = _plan_styles(
        client or get_structured_client(), design.brief, design.curriculum, catalogue,
        design if design.styles else None, change,
    )  # fmt: skip
    return _update(design, styles=styles, style_use=use, style_dropped=dropped)


def suggest_recipes(
    design: CourseDesign,
    catalogue: DesignCatalogue,
    *,
    change: str = "",
    client: StructuredLLMClient | None = None,
) -> CourseDesign:
    """Plan (or re-plan, by ``change``) the design's tutorial recipes. One model call."""
    recipes, use, dropped = _plan_recipes(
        client or get_structured_client(), design.brief, design.curriculum, catalogue,
        design if design.recipes else None, change,
    )  # fmt: skip
    return _update(design, recipes=recipes, recipe_use=use, recipe_dropped=dropped)


def require_complete(design: CourseDesign) -> None:
    """Refuse a design whose styles or recipes are not planned for its current curriculum."""
    missing = [
        name
        for name, use in (
            ("suggest_styles", design.style_use),
            ("suggest_recipes", design.recipe_use),
        )
        if use is None
    ]
    if missing:
        raise DomainRuleError(
            "The design is not complete yet.", detail=f"Run {' and '.join(missing)} first."
        )

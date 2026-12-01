"""Drafting a question style from a professor's words, for the course agent (ADR-086).

Every drafted style is built on one registered blueprint (``app.assessment.blueprints``): the
model writes the style's fields and two worked examples, and the id is built here from the
subject's prefix, never trusted. The drafter is told the blueprint's rules and the exact JSON
schema of its examples' answer key (``compose_draft_model``), so examples match the contract on
the first try. The draft then goes through the same checks a saved course style passes
(:func:`app.styles.library.add_course_style`): ids, the course's blueprints, and each example
through the blueprint's deterministic stages. An invalid draft gets one repair retry naming the
problems (and, when the model picked the blueprint itself, that blueprint's schema). Saves
nothing: ``save_style`` or ``approve_course_design`` does.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.assessment.blueprints import (
    BLUEPRINTS_BY_ID,
    QuestionBlueprint,
    compose_draft_model,
)
from app.domain.enums import Difficulty
from app.errors import MalformedModelOutputError
from app.llm import ChatTurn, StructuredLLMClient
from app.stimuli.schema import Stimulus
from app.styles.checks import check_example, check_ids
from app.styles.library import allowed_blueprint_ids, style_refusal, styles_for
from app.styles.loader import dump_style
from app.styles.schema import ExampleQuestion, QuestionStyle
from app.subjects import SubjectProfile

MAX_ATTEMPTS = 2


class DraftExample(BaseModel):
    """One worked example, in the blueprint's own fields."""

    prompt: str = Field(description="What the student is asked.")
    stimulus: Stimulus | None = Field(
        default=None,
        description="What the student reads beside the prompt, of the blueprint's stimulus "
        "kind; null when the blueprint has none (or an svg one, drawn when generated).",
    )
    answer_fields: dict[str, Any] = Field(
        description="The answer key: exactly the response fields of the blueprint's schema."
    )
    explanation: str = Field(description="Why the answer is right.")
    grounding: str = Field(default="", description="The kind of book section it comes from.")


class StyleDraft(BaseModel):
    """What the model writes; :func:`draft_style` turns it into a :class:`QuestionStyle`."""

    slug: str = Field(description="snake_case, at most 40 characters; the id is <prefix>.<slug>")
    name: str = Field(description="Short imperative, as a professor would say it")
    summary: str = Field(description="One sentence: what the student does and what it checks")
    blueprint_id: str = Field(description="One blueprint id from the list given")
    difficulty_range: list[Difficulty] = Field(min_length=1)
    checked_by: str = Field(description="How the answer is checked, in plain words")
    applies_to: list[str] = Field(
        default_factory=list, description="Kinds of subtopic the style fits"
    )
    examples: list[DraftExample] = Field(description="Exactly two real, correct examples")


SYSTEM = """\
You design question styles for an adaptive assessment system. A style is one reusable way of
asking, built on exactly one blueprint: a fixed pairing of what the student reads (the
stimulus), how they answer (the response) and how the answer is verified. A generator later
writes many questions in the style for each subtopic of the course, so the style describes a
kind of question, not one question.

Write exactly two examples. They are shown to the professor before approving, and they must be
real, correct questions that pass the blueprint's deterministic checks:
- `prompt` is what the student is asked.
- `stimulus` is the code, diagram, chart or table the student reads, of the blueprint's
  stimulus kind, following the blueprint's rules; null when the blueprint has none.
- `answer_fields` holds exactly the response fields of the blueprint's schema, nothing else.
- `explanation` says why the answer is right.
Code is executed when the blueprint says it is verified by running it: the key must be exactly
what the code prints. Use only blueprint ids the course allows. `grounding` names the kind of
book section the example comes from. Keep names short and summaries to one sentence."""


def blueprint_guide(blueprint: QuestionBlueprint) -> str:
    """The blueprint's contract for the drafter: rules, verification and the JSON Schema of
    its examples' ``answer_fields`` (the response fields of ``compose_draft_model``)."""
    schema = compose_draft_model(blueprint).model_json_schema()
    own = {"prompt", "stimulus", "explanation", "topic_id", "subtopic_ids"}
    properties = {
        name: prop for name, prop in schema.get("properties", {}).items() if name not in own
    }
    required = [name for name in schema.get("required", []) if name in properties]
    fields: dict[str, Any] = {"properties": properties, "required": required}
    if "$defs" in schema:
        fields["$defs"] = schema["$defs"]
    if blueprint.stimulus == "none":
        stimulus = "none: `stimulus` is null."
    elif blueprint.stimulus == "svg":
        stimulus = "svg, drawn by a program when questions are generated: `stimulus` is null."
    else:
        stimulus = f'`stimulus` is a {blueprint.stimulus} stimulus (kind "{blueprint.stimulus}").'
    lines = [
        f"Blueprint {blueprint.id} ({blueprint.label}): {blueprint.stimulus} stimulus, "
        f"{blueprint.response} response, {blueprint.mode} generation.",
        f"Stimulus: {stimulus}",
    ]
    if blueprint.rules:
        lines.append(f"Rules: {blueprint.rules}")
    if blueprint.mode == "programmatic":
        lines.append(
            "Examples are two static copies of what the program will compute; write them "
            "directly, no program."
        )
    lines.append(f"Verified by: {blueprint.verified_by}")
    lines.append(f"`answer_fields` (JSON Schema): {json.dumps(fields, ensure_ascii=False)}")
    return "\n".join(lines)


@dataclass(frozen=True)
class StyleDraftResult:
    yaml: str
    #: Empty when the draft passes every check; otherwise why not, after the repair retry.
    problems: list[str]
    #: The parsed style, for showing it as a card; ``None`` when the fields did not validate.
    style: QuestionStyle | None = None


def id_prefix(profile: SubjectProfile, existing: list[QuestionStyle]) -> str:
    """The prefix every style of this course uses: the library's (``py``), or the course's own.

    A course with no styles yet gets ``c<course id>`` for a custom subject (it owns its key) and
    the letters of the preset id otherwise (``physics``, ``mlllms``).
    """
    if existing:
        return existing[0].id.split(".", 1)[0]
    if profile.subject_id == "custom" and profile.course_id is not None:
        return f"c{profile.course_id}"
    return re.sub(r"[^a-z0-9]", "", profile.subject_id.lower()) or "s"


def _style_id(prefix: str, slug: str) -> str:
    clean = slug.strip().lower().removeprefix(f"{prefix}.")
    clean = re.sub(r"[^a-z0-9]+", "_", clean).strip("_")[:60] or "style"
    if not clean[0].isalpha():
        clean = f"s_{clean}"[:60]
    return f"{prefix}.{clean}"


def _catalog_lines(allowed: list[str]) -> str:
    return "\n".join(
        f"- {bp.id}: {bp.label}. Use for: {bp.when_to_use} Verified: {bp.verified_by}"
        for bp in (BLUEPRINTS_BY_ID[blueprint_id] for blueprint_id in allowed)
    )


def _prompt(
    profile: SubjectProfile,
    existing: list[QuestionStyle],
    description: str,
    current: str | None,
    blueprint_id: str | None,
) -> str:
    allowed = allowed_blueprint_ids(profile)
    if blueprint_id is not None and blueprint_id in BLUEPRINTS_BY_ID:
        parts = [
            f"Use exactly blueprint_id {blueprint_id}.",
            blueprint_guide(BLUEPRINTS_BY_ID[blueprint_id]),
        ]
    else:
        parts = [f"The course's blueprints (choose one):\n{_catalog_lines(allowed)}"]
    if existing:
        names = "; ".join(f"{style.id}: {style.name}" for style in existing)
        parts.append(f"Styles this course already has (do not repeat them): {names}")
        # Only blueprint styles show the shape to copy: a legacy library style's examples
        # (options, code, solution) are not a blueprint example's fields.
        if shaped := [style for style in existing if style.blueprint_id is not None][:2]:
            shown = "\n---\n".join(dump_style(style) for style in shaped)
            parts.append(f"Some of them in full, for their shape:\n{shown}")
    if current:
        parts.append(f"The style to revise:\n{current}")
        parts.append(f"Revise it as the professor asks: {description}")
    else:
        parts.append(f"Design a new style for what the professor asks: {description}")
    return "\n\n".join(parts)


def _problems(
    style: QuestionStyle, profile: SubjectProfile, existing: list[QuestionStyle]
) -> list[str]:
    problems: list[str] = []
    if style.id in {s.id for s in existing}:
        problems.append(f"the id {style.id} is taken; choose another slug")
    refusal = style_refusal(style, profile)
    if refusal is not None:
        allowed = ", ".join(allowed_blueprint_ids(profile))
        problems.append(f"{refusal[1]} Choose one of: {allowed}")
    problems += check_ids({profile.storage_key: [*existing, style]})
    problems += [p for n in range(len(style.examples)) for p in check_example(style, n)]
    return problems


def _style_data(draft: StyleDraft, blueprint_id: str | None) -> dict[str, Any]:
    data = draft.model_dump(mode="json", exclude={"slug", "examples"})
    if blueprint_id is not None:
        data["blueprint_id"] = blueprint_id
    data["examples"] = [
        ExampleQuestion(
            prompt=example.prompt,
            stimulus=example.stimulus,
            answer_fields=example.answer_fields,
            explanation=example.explanation,
            grounding=example.grounding,
        ).model_dump(mode="json", exclude_none=True)
        for example in draft.examples
    ]
    return data


def draft_style(
    session: Session,
    profile: SubjectProfile,
    client: StructuredLLMClient,
    description: str,
    current_yaml: str | None = None,
    *,
    blueprint_id: str | None = None,
) -> StyleDraftResult:
    """A style drafted (or ``current_yaml`` revised) from the professor's words. Saves nothing.

    ``blueprint_id`` fixes the blueprint (the course designer passes the one the professor
    approved); without it the model picks one of the course's. The returned YAML is what
    ``save_style`` takes. When ``problems`` is not empty the draft still failed after the
    repair retry; it comes back anyway so it can be fixed by hand.
    """
    existing = styles_for(session, profile)
    prefix = id_prefix(profile, existing)
    if current_yaml:
        # A revision keeps its own id, so drop it from the "taken" list.
        existing = [s for s in existing if f"id: {s.id}" not in current_yaml]
    prompt = _prompt(profile, existing, description, current_yaml, blueprint_id)
    asking = prompt
    history: list[ChatTurn] = []
    last_yaml = current_yaml or ""
    problems: list[str] = []
    style: QuestionStyle | None = None
    for _ in range(MAX_ATTEMPTS):
        try:
            draft = client.complete_structured(
                system=SYSTEM,
                prompt=asking,
                response_model=StyleDraft,
                **({"history": tuple(history)} if history else {}),
            )
        except MalformedModelOutputError as exc:
            problems = [f"the reply did not match the requested structure ({exc.detail or ''})"]
            asking = f"{prompt}\n\nYour last reply could not be read: {problems[0]}. Try again."
            continue
        data = _style_data(draft, blueprint_id)
        try:
            style = QuestionStyle.model_validate(
                {**data, "id": _style_id(prefix, draft.slug), "subject": profile.storage_key}
            )
        except ValidationError as exc:
            style = None
            problems = [
                f"{'.'.join(str(part) for part in error['loc']) or 'style'}: {error['msg']}"
                for error in exc.errors()
            ]
            last_yaml = json.dumps(data, indent=2)
        else:
            problems = _problems(style, profile, existing)
            last_yaml = dump_style(style)
        if not problems:
            break
        history = [("user", prompt), ("assistant", json.dumps(draft.model_dump(mode="json")))]
        listed = "\n".join(f"- {problem}" for problem in problems)
        asking = f"That style cannot be used:\n{listed}\nWrite it again, fixing these."
        chosen = BLUEPRINTS_BY_ID.get(data.get("blueprint_id") or "")
        if blueprint_id is None and chosen is not None:
            asking += f"\n\n{blueprint_guide(chosen)}"
    return StyleDraftResult(yaml=last_yaml, problems=problems, style=style)

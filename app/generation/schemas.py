"""Instructor response models for base question generation.

Each draft model is the structured output schema for one :class:`~app.domain.enums.QuestionType`.
They are kept plain and field-based so Instructor can validate LLM responses without unions.

Storage encoding maps drafts into domain :class:`~app.domain.questions.Question` fields and
its ``content`` object.
"""

from __future__ import annotations

import hashlib
import random
import re
from functools import cache
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field, create_model, model_validator

from app.domain.drafts import TaxonomyClaim
from app.domain.enums import QuestionKind, QuestionType
from app.figures.schema import ChartFigure, DiagramFigure
from app.responses.base import shuffle_key

if TYPE_CHECKING:
    from app.assessment.blueprints import QuestionBlueprint
    from app.styles.schema import QuestionStyle


def scoring_kind_for(question_type: QuestionType) -> QuestionKind:
    """Map assessment format to the fixed scoring mode for that type (its module's)."""
    from app.question_types import get_type

    return get_type(question_type).kind


#: Figure kinds the generator writes itself, and the field each adds to a draft (ADR-080).
#: A computed figure is drawn by a program instead (``app.generation.computed``).
WRITTEN_FIGURES: dict[str, type[DiagramFigure] | type[ChartFigure]] = {
    "diagram": DiagramFigure,
    "chart": ChartFigure,
}


def response_model_for(
    question_type: QuestionType, style: QuestionStyle | None = None
) -> type[TaxonomyClaim]:
    """The structured-output schema the LLM must return for this type (its module's).

    When ``style`` asks for a diagram or chart, the type's draft model with a required
    ``figure`` of that kind; the type's own validators still run. Otherwise the type's draft
    model itself, so a style without a figure is asked for exactly what it was before.
    """
    from app.question_types import get_type

    model = get_type(question_type).draft_model
    kind = style.figure if style is not None else "none"
    if kind in WRITTEN_FIGURES:
        return with_figure(model, kind)
    return model


@cache
def with_figure(model: type[TaxonomyClaim], kind: str) -> type[TaxonomyClaim]:
    """``model`` with a required ``figure`` of ``kind``: one class per pair, built once.

    A subclass, so ``app.question_types.type_for_draft`` still finds the type by its class
    hierarchy, and the whole draft (figure included) goes into the question's ``content``.
    """
    figure = WRITTEN_FIGURES[kind]
    return create_model(
        f"{model.__name__}With{kind.title()}",
        __base__=model,
        __module__=model.__module__,
        figure=(
            figure,
            Field(
                description=f"The {kind} the student reads to answer; `alt` describes it fully "
                "in words.",
            ),
        ),
    )


class MultipleChoiceDraft(TaxonomyClaim):
    """Multiple-choice question draft."""

    prompt: str = Field(min_length=1)
    options: list[str] = Field(min_length=2)
    correct_option_index: int = Field(ge=0)
    explanation: str = Field(min_length=1)

    @model_validator(mode="after")
    def _correct_option_index_is_within_options(self) -> MultipleChoiceDraft:
        if self.correct_option_index >= len(self.options):
            msg = "correct_option_index must refer to an option."
            raise ValueError(msg)
        return self


#: An option letter in an explanation: "option B", "choice (C)", "answer D", or "(A)".
_LETTER_REFERENCE = re.compile(
    r"\b((?i:option|choice|answer)\s+\(?)([A-Z])(\)?)(?!\w)|(\()([A-Z])(\))"
)


def option_order(prompt: str, count: int) -> list[int]:
    """The shuffle :func:`shuffle_options` applies: position ``i`` holds old option ``order[i]``.

    Seeded by the prompt, so it can be recomputed from a stored question (the answer check maps
    an option index its program printed in the model's own order through it).
    """
    order = list(range(count))
    seed = int(hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16], 16)
    random.Random(seed).shuffle(order)
    return order


def shuffle_options(draft: MultipleChoiceDraft) -> MultipleChoiceDraft:
    """The draft with its options in an order seeded by the prompt, answer index following.

    Models put the correct answer first far more often than chance (7 of 9 at A in one
    round); the drift check only reports that. The seed is the prompt's hash, so the same
    draft always shuffles the same way. Letter references in the explanation ("option B",
    "(B)") are rewritten to the new letters in one pass; other text is untouched.
    """
    order = option_order(draft.prompt, len(draft.options))
    new_letter = {chr(ord("A") + old): chr(ord("A") + new) for new, old in enumerate(order)}

    def relabel(match: re.Match[str]) -> str:
        prefix, letter, suffix = (
            match.group(1, 2, 3) if match.group(2) is not None else match.group(4, 5, 6)
        )
        return f"{prefix}{new_letter.get(letter, letter)}{suffix}"

    return draft.model_copy(
        update={
            "options": [draft.options[old] for old in order],
            "correct_option_index": order.index(draft.correct_option_index),
            "explanation": _LETTER_REFERENCE.sub(relabel, draft.explanation),
        }
    )


class TrueFalseDraft(TaxonomyClaim):
    """True/false question draft."""

    prompt: str = Field(min_length=1)
    correct_answer: bool
    explanation: str = Field(min_length=1)


class OutputPredictionDraft(TaxonomyClaim):
    """Output-prediction question draft."""

    prompt: str = Field(min_length=1)
    code: str = Field(min_length=1)
    expected_output: str = Field(min_length=1)
    explanation: str = Field(min_length=1)


class ExecutableTestCase(BaseModel):
    """One hybrid stdin/stdout/assert case for executable question types."""

    model_config = ConfigDict(populate_by_name=True)

    stdin: str = ""
    stdout: str | None = None
    assert_code: str | None = Field(default=None, alias="assert")

    @model_validator(mode="after")
    def _requires_stdout_or_assert(self) -> ExecutableTestCase:
        if self.stdout is None and self.assert_code is None:
            raise ValueError("each test needs stdout or assert")
        return self


class CodeCompletionDraft(TaxonomyClaim):
    """Code-completion question draft."""

    prompt: str = Field(min_length=1)
    code: str = Field(min_length=1)
    reference_solution: str = Field(min_length=1)
    tests: list[ExecutableTestCase] = Field(min_length=1)
    explanation: str = Field(min_length=1)


class DebuggingDraft(TaxonomyClaim):
    """Debugging question draft."""

    prompt: str = Field(min_length=1)
    code: str = Field(min_length=1)
    reference_solution: str = Field(min_length=1)
    tests: list[ExecutableTestCase] = Field(min_length=1)
    explanation: str = Field(min_length=1)


class ParsonsBlock(BaseModel):
    """One Parsons puzzle block with display text and indent level."""

    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    indent: int = Field(ge=0)


class ParsonsDraft(TaxonomyClaim):
    """Parsons (code ordering) question draft."""

    prompt: str = Field(min_length=1)
    blocks: list[ParsonsBlock] = Field(min_length=1)
    correct_order: list[str] = Field(min_length=1)
    explanation: str = Field(min_length=1)

    @model_validator(mode="after")
    def _correct_order_refs_known_blocks(self) -> ParsonsDraft:
        block_ids = {block.id for block in self.blocks}
        unknown = [block_id for block_id in self.correct_order if block_id not in block_ids]
        if unknown:
            msg = f"correct_order references unknown block ids: {', '.join(unknown)}"
            raise ValueError(msg)
        return self


class CodingDraft(TaxonomyClaim):
    """Open coding question draft."""

    prompt: str = Field(min_length=1)
    reference_solution: str = Field(min_length=1)
    tests: list[ExecutableTestCase] = Field(min_length=1)
    explanation: str = Field(min_length=1)


_FENCE = re.compile(r"\n*```[^\n`]*\n(.*?)\n?```\n*", re.DOTALL)


def _code_lines(text: str) -> list[str]:
    """``text``'s code lines with all whitespace removed, blank and comment-only lines dropped.

    Models re-indent (or flatten) code and add a heading comment when they paste it into a
    prompt; neither makes it different code.
    """
    lines = ("".join(line.split()) for line in text.splitlines())
    return [line for line in lines if line and not line.startswith(("#", "//"))]


def drop_repeated_code(prompt: str, code: object) -> str:
    """``prompt`` without any code block that repeats ``code``.

    A type with a ``code`` field shows that code under the prompt itself, so a model that also
    pastes it into the prompt shows the student the same code twice. Blocks with other code
    are kept.
    """
    if not isinstance(code, str) or not code.strip() or "```" not in prompt:
        return prompt
    target = _code_lines(code)
    kept = _FENCE.sub(lambda m: "\n\n" if _code_lines(m.group(1)) == target else m.group(0), prompt)
    return kept.strip() or prompt


def prompt_fields_from_draft(draft: BaseModel) -> tuple[str, str | None, str | None]:
    """Map a validated draft into legacy prompt columns for edit/review invariants.

    Every question type's prompt column comes through here, written or computed.
    """
    from app.question_types import type_for_draft

    columns = type_for_draft(draft).columns_from_draft(draft)
    prompt = drop_repeated_code(columns.prompt, getattr(draft, "code", None))
    return prompt, columns.reference_solution, columns.tests


def build_content(
    draft: BaseModel,
    *,
    sources: list[dict[str, object]] | None = None,
    model: str | None = None,
) -> dict[str, object]:
    """Combine a draft with its grounding metadata for the ``content`` column."""
    payload: dict[str, object] = draft.model_dump(mode="json")
    if sources is not None:
        payload["sources"] = sources
    if model is not None:
        payload["model"] = model
    return payload


# --- blueprint drafts (ADR-086) --------------------------------------------------------------

#: Draft keys that are the generator's classification, not part of the question it wrote.
TAXONOMY_KEYS = ("topic_id", "subtopic_ids")


def shuffle_choice_content(content: dict[str, Any]) -> dict[str, Any]:
    """A multiple-choice content dict with its options in the prompt-seeded order of
    :func:`shuffle_options` (answer index and option letters in the explanation following).
    A key out of range is left for the checks to reject, never silently changed."""
    options = content.get("options")
    index = content.get("correct_option_index")
    if (
        not isinstance(options, list)
        or not isinstance(index, int)
        or isinstance(index, bool)
        or not 0 <= index < len(options)
    ):
        return dict(content)
    order = option_order(shuffle_key(content), len(options))
    return _relabel_explanation(
        {
            **content,
            "options": [options[old] for old in order],
            "correct_option_index": order.index(index),
        },
        order,
    )


def _relabel_explanation(content: dict[str, Any], order: list[int]) -> dict[str, Any]:
    """``content`` with option letters in its explanation ("option B", "(B)") moved to where
    the shuffle ``order`` put those options; other text is untouched."""
    explanation = content.get("explanation")
    if not isinstance(explanation, str):
        return content
    new_letter = {chr(ord("A") + old): chr(ord("A") + new) for new, old in enumerate(order)}

    def relabel(match: re.Match[str]) -> str:
        prefix, letter, suffix = (
            match.group(1, 2, 3) if match.group(2) is not None else match.group(4, 5, 6)
        )
        return f"{prefix}{new_letter.get(letter, letter)}{suffix}"

    return {**content, "explanation": _LETTER_REFERENCE.sub(relabel, explanation)}


def blueprint_content(blueprint: QuestionBlueprint, draft: BaseModel) -> dict[str, Any]:
    """A validated blueprint draft as question content: taxonomy ids dropped, and the options
    of a ``multiple_choice`` / ``multiple_select`` response deterministically shuffled
    (models put the right answer first far more often than chance)."""
    content = {
        key: value
        for key, value in draft.model_dump(mode="json").items()
        if key not in TAXONOMY_KEYS
    }
    if blueprint.response == "multiple_choice":
        return shuffle_choice_content(content)
    if blueprint.response == "multiple_select":
        from app.responses.multiple_select import shuffle_options as shuffle_many

        shuffled = shuffle_many(content)
        if shuffled.get("options") == content.get("options"):
            return shuffled  # not shuffled (an invalid key is left for the checks)
        order = option_order(shuffle_key(content), len(content["options"]))
        return _relabel_explanation(shuffled, order)
    return content


def blueprint_columns(
    blueprint: QuestionBlueprint, content: dict[str, Any]
) -> tuple[str, str | None, str | None]:
    """``(prompt, reference_solution, tests)`` columns of a blueprint question: the prompt,
    what a reviewer sees as the answer (its response's ``reference_answer``), and the hidden
    tests of a code-editor response as JSON."""
    import json

    from app.responses import get_response

    tests = content.get("tests")
    return (
        str(content.get("prompt", "")),
        get_response(blueprint.response).reference_answer(content),
        json.dumps(tests) if isinstance(tests, list) else None,
    )

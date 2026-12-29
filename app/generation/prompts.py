"""Type-specific user prompts for textbook-grounded question generation."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.assessment.catalog import FIGURE_KINDS_BY_ID
from app.domain.enums import QuestionType
from app.evaluation.prompts import difficulty_bands
from app.figures.schema import MERMAID_KINDS
from app.generation.principles import common_system
from app.generation.spec import MAX_CLAIMED_SUBTOPICS, QuestionSpec
from app.persistence.models import CurriculumVersionRow, SubtopicRow
from app.styles.schema import QuestionStyle
from app.subjects import PYTHON_PROFILE, SubjectProfile

if TYPE_CHECKING:
    from app.assessment.blueprints import QuestionBlueprint

CLASSIFICATION_INSTRUCTION = f"""Classify your own question.
Choose the one topic it belongs to and set topic_id to that topic's numeric id.
Then set subtopic_ids to the ids of the subtopics your question actually
assesses -- at least one, at most {MAX_CLAIMED_SUBTOPICS}, all of them under the
topic you chose. Use only ids from the taxonomy below.

Write the question the section supports, then classify what you wrote. Do not
bend the question toward a subtopic that reads as a neater fit."""


def base_type_instruction(question_type: QuestionType) -> str:
    """The shipped instruction for a type, before anything is learned (its module's).

    Raises:
        FeatureNotAvailableError: the type is in the enum but its module has not landed.
    """
    from app.errors import FeatureNotAvailableError
    from app.question_types import get_type

    try:
        return get_type(question_type).instruction
    except KeyError as error:
        raise FeatureNotAvailableError(
            f"The {question_type.value} question type is not built yet.",
            detail=str(error),
        ) from error


#: Hex characters of the digest that names one instruction. Short enough to read
#: in a table, wide enough that two instructions will not collide in one bank.
_FINGERPRINT_CHARS = 8


def instruction_fingerprint(instruction: str) -> str:
    """Name the exact instruction text a question was generated from (ADR-040).

    The generator's equivalent of the judges' ``rubric_version`` (ADR-038), and a
    fingerprint for the same reason: the identity has to be the *content*. A
    counter cannot tell two instructions apart when both have been relearned the
    same number of times, and ``updated_at`` says when the text changed without
    saying what it changed to.

    Without this, every question in the bank is stamped ``base@1`` and nothing
    records which instruction produced it -- so "are questions written after that
    refresh approved more often?" has no data behind it.
    """
    return hashlib.sha256(instruction.encode("utf-8")).hexdigest()[:_FINGERPRINT_CHARS]


def render_taxonomy(version: CurriculumVersionRow) -> str:
    """Render the whole approved taxonomy as the id list the model chooses from.

    The entire tree goes into the prompt, not a pre-selected branch: the point of
    letting the generator classify is that nothing upstream has decided where the
    section belongs.
    """
    lines: list[str] = []
    for topic in version.topics:
        lines.append(f"[topic {topic.id}] {topic.name}")
        for subtopic in topic.subtopics:
            description = f" -- {subtopic.description}" if subtopic.description else ""
            lines.append(f"  [subtopic {subtopic.id}] {subtopic.name}{description}")
    return "\n".join(lines)


#: Characters of one accepted example question shown to the generator. Enough to show the
#: level and shape the professor accepted, not so much that it is copied.
EXAMPLE_PROMPT_CHARS = 600


#: Characters of the professor's comment shown with an example or a rejected question.
COMMENT_CHARS = 300


@dataclass(frozen=True)
class ShownExample:
    """An example question with the professor's comment on it, if they left one."""

    text: str
    comment: str | None = None


@dataclass(frozen=True)
class RejectedExample:
    """A similar question the professor rejected, and why (reasons, then comment)."""

    text: str
    because: str


@dataclass(frozen=True)
class RoundExamples:
    """What a round target is shown from memory and the bank (ADR-063 point 3), as prompt text.

    ``accepted``: approved questions of the same type, subtopic and difficulty -- match their
    level. ``style_only``: approved questions of the same type from elsewhere -- match their
    form, not their content or level. Either may carry the professor's comment. ``in_bank``:
    the nearest existing questions of the cell, which the new question must not repeat.
    ``rejected``: at most one similar question the professor rejected, with why. ``avoid``:
    what failed attempts of approved questions of this type and subtopic got wrong.
    """

    accepted: Sequence[str | ShownExample] = ()
    style_only: Sequence[str | ShownExample] = ()
    in_bank: Sequence[str] = ()
    rejected: RejectedExample | None = None
    avoid: Sequence[str] = ()


def _shown(texts: Sequence[str]) -> list[str]:
    return [text.strip()[:EXAMPLE_PROMPT_CHARS] for text in texts if text and text.strip()]


def _shown_examples(items: Sequence[str | ShownExample]) -> list[tuple[str, str | None]]:
    """``(text, comment)`` per non-empty example, both trimmed to their limits."""
    shown = []
    for item in items:
        example = item if isinstance(item, ShownExample) else ShownExample(item)
        for text in _shown([example.text]):
            comment = (example.comment or "").strip()[:COMMENT_CHARS] or None
            shown.append((text, comment))
    return shown


def _with_comment(line: str, comment: str | None) -> list[str]:
    return [line] + ([f"  Professor's comment: {comment}"] if comment else [])


#: Mermaid diagram types the generator is told to use: every type the validator accepts
#: (``app.figures.mermaid_problems``) except the state diagram, whose labels overlap.
_DIAGRAM_KINDS = tuple(kind for kind in MERMAID_KINDS if not kind.startswith("stateDiagram"))

#: Rules for any figure (ADR-080). Subject-neutral by rule: ``tests/test_figure_styles.py``
#: scans every line here for subject words.
FIGURE_RULES = (
    "The student must read the figure to answer: ask about what it shows, and do not repeat "
    "its content in the prompt.",
    "The figure must not give the answer away: no highlighted, marked or labelled answer, and "
    "no caption or title that states it.",
    "Label every node, edge that matters, axis and series, with the names the prompt uses.",
    "Set `alt` to a full description in words of everything the figure shows (every node and "
    "connection, or every value), so a reader who cannot see it can still answer.",
)

#: Rules for each figure kind the generator writes itself.
FIGURE_KIND_RULES: dict[str, tuple[str, ...]] = {
    "diagram": (
        'Set `figure` to {"kind": "diagram", "source": <Mermaid source>, "alt", "caption"}.',
        f"The source starts with one of: {', '.join(_DIAGRAM_KINDS)}.",
        "Draw states and transitions (state machines, automata, life cycles) as a flowchart "
        "with labelled edges, not a stateDiagram: its labels overlap.",
        "No click, init directives, links or scripts. Mermaid has no escapes: write "
        'A["label"], and #quot; for a quote inside a label.',
    ),
    "chart": (
        'Set `figure` to {"kind": "chart", "chart": {"type", "data": {"labels", "datasets": '
        '[{"label", "data"}]}, "x_title", "y_title"}, "alt", "caption"}.',
        "`type` is bar, line, pie, doughnut or scatter. Each dataset has one number per label; "
        'a scatter chart has no labels and its data are {"x", "y"} points.',
        "Set `x_title` and `y_title` (with units where there are any). Keep the data small "
        "enough to read values off the chart.",
    ),
}


#: Types whose student view shows the question's ``code`` under the prompt (the backend
#: types' ``student_view``: output prediction, code completion, debugging).
CODE_SHOWN_TYPES = frozenset(
    {QuestionType.OUTPUT_PREDICTION, QuestionType.CODE_COMPLETION, QuestionType.DEBUGGING}
)

#: Replaces the first figure rule when the student also sees the code: the answer comes from
#: the code, so a figure the student "must read" would only repeat what the code states.
FIGURE_WITH_CODE_RULE = (
    "The student also sees this question's code, and the answer comes from the code. The "
    "figure only illustrates it: never ask the student to read from the figure anything the "
    "code already states."
)


def figure_rules(kind: str, *, shows_code: bool = False) -> list[str]:
    """The block a figure style adds to a round target: what the figure must and must not do."""
    label = FIGURE_KINDS_BY_ID[kind].label.lower() if kind in FIGURE_KINDS_BY_ID else kind
    rules = (FIGURE_WITH_CODE_RULE, *FIGURE_RULES[1:]) if shows_code else FIGURE_RULES
    return [
        f"Every question in this style shows the student a {label}.",
        *(f"- {rule}" for rule in (*rules, *FIGURE_KIND_RULES.get(kind, ()))),
    ]


def render_round_target(
    *,
    subtopic: SubtopicRow,
    topic_name: str,
    style: QuestionStyle | None,
    examples: RoundExamples | None = None,
    facet: str | None = None,
) -> str:
    """The block a round spec adds: the subtopic, the style, examples, what not to repeat.

    A round is aimed (docs/QUESTION_SETUP_PLAN.md): unlike section-only generation, the
    subtopic is part of the request, and the topic judge then checks the question really
    assesses it. The model still classifies its own question; it is told the target id must
    be among the ones it names.
    """
    description = f" -- {subtopic.description}" if subtopic.description else ""
    lines = [
        "--- target ---",
        f"The question must assess this subtopic: [subtopic {subtopic.id}] {subtopic.name}"
        f"{description} (topic: {topic_name}).",
        f"Set topic_id to its topic and include {subtopic.id} in subtopic_ids.",
    ]
    if facet:
        lines.append(
            f"Assess this facet of the subtopic: {facet}. Other questions cover its other facets."
        )
    if style is not None:
        lines += [
            "",
            f"Write it in this question style: {style.name}.",
            f"What the student does: {style.summary}",
            f"How the answer is checked: {style.checked_by}",
            "The subtopic and facet above decide what the question assesses; the style decides "
            "only its form. If the style's wording points to a different skill, keep its form "
            "and assess this subtopic and facet.",
        ]
        if style.figure != "none":
            lines += [
                "",
                *figure_rules(style.figure, shows_code=style.question_type in CODE_SHOWN_TYPES),
            ]
    examples = examples or RoundExamples()
    number = 0
    accepted = _shown_examples(examples.accepted)
    if accepted:
        lines += [
            "",
            "The professor accepted these questions for the same subtopic and difficulty. "
            "Match their level and quality; do not copy or paraphrase them.",
        ]
        for number, (text, comment) in enumerate(accepted, start=1):
            lines += _with_comment(f"Example {number}: {text}", comment)
    style_only = _shown_examples(examples.style_only)
    if style_only:
        lines += [
            "",
            "Style only: the professor accepted these questions of the same type for other "
            "subtopics or difficulties. Match their form only, not their content or level.",
        ]
        for offset, (text, comment) in enumerate(style_only, start=1):
            lines += _with_comment(f"Example {number + offset} (style only): {text}", comment)
    rejected = examples.rejected
    rejected_text = _shown([rejected.text]) if rejected else []
    because = rejected.because.strip()[:COMMENT_CHARS] if rejected else ""
    if rejected_text and because:
        lines += [
            "",
            f"The professor rejected a similar question because: {because}",
            "Do not repeat that mistake.",
            f"Rejected: {rejected_text[0]}",
        ]
    avoid = _shown(examples.avoid)
    if avoid:
        lines += [
            "",
            "Earlier drafts for this subtopic failed these checks before a fixed version was "
            "approved. Avoid the same mistakes:",
        ]
        for index, text in enumerate(avoid, start=1):
            lines.append(f"Avoid {index}: {text}")
    in_bank = _shown(examples.in_bank)
    if in_bank:
        lines += [
            "",
            "Already in the bank for this subtopic and difficulty -- assess something "
            "different from each of these:",
        ]
        for index, text in enumerate(in_bank, start=1):
            lines.append(f"Existing {index}: {text}")
    lines.append("--- end target ---")
    return "\n".join(lines)


#: What a draft's ``stimulus`` field is, per stimulus kind of a blueprint.
STIMULUS_INSTRUCTIONS: dict[str, str] = {
    "none": "There is no stimulus: the prompt is the whole question.",
    "code": 'Set `stimulus` to {"kind": "code", "language", "source"}: the program the '
    "student reads. Do not repeat it in the prompt.",
    "diagram": 'Set `stimulus` to {"kind": "diagram", "source": <Mermaid source>, "alt", '
    '"caption"}.',
    "chart": 'Set `stimulus` to {"kind": "chart", "chart": {"type", "data": {"labels", '
    '"datasets": [{"label", "data"}]}, "x_title", "y_title"}, "alt", "caption"}.',
    "table": 'Set `stimulus` to {"kind": "table", "columns", "rows", "alt", "caption"}.',
    "svg": "The stimulus is an SVG drawn by the program.",
}

#: Stimuli the student reads as a picture; the figure rules apply to these only.
_VISUAL_STIMULI = frozenset({"diagram", "chart", "table"})

#: Rules for a code stimulus, in place of the figure rules: code is not a figure, and the
#: figure rules made the model call it one and copy the expected output into comments.
CODE_STIMULUS_RULES = (
    'In the prompt, refer to it as "the code"; never call it the stimulus, a figure or a diagram.',
    "The prompt and the code's comments must not give the answer away: do not state the "
    "missing code, the fix or the form it takes, nor the output when the student predicts it.",
)

#: Added when the student writes code (completion, debugging): the tests are the spec, so the
#: prompt must state it, or an exact-output test is unanswerable.
CODE_EDITOR_RULE = (
    "State in the prompt exactly what the finished program must do, including any exact "
    "text it must print, so a student can pass every test from the prompt and the code alone."
)


def blueprint_instruction(blueprint: QuestionBlueprint) -> str:
    """The shipped instruction for a blueprint question (ADR-086): what the student does, the
    stimulus contract, the blueprint's fixed rules and what is verified deterministically.

    Subject-neutral: everything here comes from the code-owned blueprint catalog.
    """
    lines = [
        f"Question form: {blueprint.label}.",
        f"Use it for: {blueprint.when_to_use}",
        STIMULUS_INSTRUCTIONS[blueprint.stimulus],
    ]
    if blueprint.stimulus in _VISUAL_STIMULI:
        lines += [f"- {rule}" for rule in FIGURE_RULES[:2]]
    elif blueprint.stimulus == "code":
        lines += [f"- {rule}" for rule in CODE_STIMULUS_RULES]
        if blueprint.response == "code_editor":
            lines.append(f"- {CODE_EDITOR_RULE}")
    if blueprint.rules:
        lines.append(blueprint.rules)
    lines.append(
        f"Checked before it is accepted: {blueprint.verified_by} A draft that fails this is "
        "rejected and sent back with the evidence."
    )
    return "\n".join(lines)


def build_prompt(
    spec: QuestionSpec,
    *,
    section_text: str,
    citation: str,
    taxonomy: str,
    type_instruction: str | None = None,
    instructor_feedback: str | None = None,
    profile: SubjectProfile = PYTHON_PROFILE,
    target_block: str | None = None,
    follow_up: str | None = None,
) -> tuple[str, str]:
    """Build the shared system instruction and one format-specific user prompt.

    ``type_instruction`` overrides the shipped entry for this type. That slot is
    where personalization lives (ADR-033): the professor's learned requirements
    replace the one-liner rather than arriving as a block appended after the
    prompt. Absent, the shipped text is used, which is what a type nobody has
    reviewed gets.

    ``instructor_feedback`` is present only when an instructor asked for a new
    version of an existing question. It is spliced in after the source text as a
    binding requirement for the rewrite. It is deliberately kept in the immutable
    prompt rather than seeded into the retry loop's ``--- correction ---`` block
    (:mod:`app.generation.attempts`), which is framed as "your previous answer
    was rejected" and is the wrong lifecycle for instructor intent.

    ``target_block`` (:func:`render_round_target`) is set only for a round spec and goes
    after the source text, before classification. Absent, the prompt is byte-for-byte the
    section-only prompt.

    ``follow_up`` is the hard-cell second step: a question that already passed the answer
    check, with the instruction to make it harder. Absent, the prompt is unchanged.
    """
    feedback_block = ""
    if instructor_feedback and instructor_feedback.strip():
        feedback_block = f"""

--- instructor feedback ---
An earlier version of this question was generated and an instructor asked for a
new one, with this feedback. Treat it as a binding requirement, not a
suggestion. Write a NEW question that resolves it while still satisfying every
rule above. Do not reproduce the earlier question.

{instructor_feedback.strip()}
--- end instructor feedback ---"""

    target_text = f"\n\n{target_block}" if target_block else ""
    follow_up_block = ""
    if follow_up and follow_up.strip():
        follow_up_block = f"""

--- make it harder ---
{follow_up.strip()}
--- end make it harder ---"""
    blueprint = None
    if spec.blueprint_id is not None:
        from app.assessment.blueprints import get_blueprint

        blueprint = get_blueprint(spec.blueprint_id)
        form = f'"{blueprint.label}" ({blueprint.id})'
        instruction = type_instruction or blueprint_instruction(blueprint)
    else:
        form = spec.question_type.value
        instruction = type_instruction or base_type_instruction(spec.question_type)
    user = f"""Create a {spec.difficulty.value} {form} question.

Difficulty, for a student who has just studied the section below and nothing beyond it:
{difficulty_bands(profile)}

Source citation: {citation}

Type-specific requirements:
{instruction}

Use this section text as the grounding source:
--- section text ---
{section_text}
--- end section text ---{feedback_block}{target_text}{follow_up_block}

{CLASSIFICATION_INSTRUCTION}

--- taxonomy ---
{taxonomy}
--- end taxonomy ---"""
    return common_system(profile, blueprint), user

"""Shared grounding rules for structured base-question generation."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.subjects import PYTHON_PROFILE, SubjectProfile

if TYPE_CHECKING:
    from app.assessment.blueprints import QuestionBlueprint

#: Question types whose answers are numbers or formulas; their courses write math in LaTeX.
MATH_TYPES = frozenset({"numeric_response", "equation_response"})
#: Blueprint responses that are numbers or formulas, and those that carry answer options.
MATH_RESPONSES = frozenset({"numeric", "equation"})
OPTION_RESPONSES = frozenset({"multiple_choice", "multiple_select"})
#: Blueprint stimuli the app draws (a picture the student reads, not text).
DRAWN_STIMULI = {"diagram": "diagram", "chart": "chart", "table": "table", "svg": "figure"}


def common_system(profile: SubjectProfile, blueprint: QuestionBlueprint | None = None) -> str:
    """The generator's system prompt for one subject.

    Code-only wording (variable names, language features, tests) appears only when
    a chosen question type runs code. The Python profile gives the shipped text.

    With a ``blueprint`` (ADR-086), every field rule follows that blueprint, not the course:
    option rules only for an option response, math only for a numeric or equation one, and
    placement in its ``stimulus`` (never a legacy ``figure`` or ``code`` field). Without one,
    the legacy text is unchanged (``tests/golden``).
    """
    if profile.has_code_types:
        grounding = f"""You create one accurate {profile.phrase} assessment question.
Ground the assessed skill in the supplied textbook section. You may use fresh
variable names, literals, and examples, but do not assess an untaught {profile.code_language}
feature or claim the section says something it does not. Keep the requested
difficulty within the taught skill. The question must contain everything a student
needs to answer it. Students never see the textbook, and the section is only an
excerpt: it may start or end mid-sentence and refer to figures, tables or equations
you cannot see. Do not mention the book, chapter, section, passage, or anything in it
the student cannot see, in the prompt, options, or explanation (never "according to
the chapter"); state any definition the question relies on.
Any code you show -- in the prompt, an option, or a snippet --
must behave exactly as the question and its answer claim: code meant to run must
run, and code meant to fail must fail in the way the answer says. If code reads
input, state the exact text the user types; do not replace the input call with a
fixed value. {_code_placement(blueprint)}
{runtime_libraries()}
Return only the requested structured fields; ensure the reference answer,
explanation, and any tests agree with the question."""
    else:
        grounding = f"""You create one accurate {profile.phrase} assessment question.
Ground the assessed skill in the supplied textbook section. You may use fresh
names, values, and examples, but do not assess an untaught idea or claim the
section says something it does not. Keep the requested difficulty within the
taught skill. The question must contain everything a student needs to answer it.
Students never see the textbook, and the section is only an excerpt: it may start
or end mid-sentence and refer to figures, tables or equations you cannot see. Do not
mention the book, chapter, section, passage, or anything in it the student cannot
see, in the prompt, options, or explanation (never "according to the chapter");
state any definition the question relies on.
Return only the requested structured fields; ensure the reference answer and
explanation agree with the question."""
    return f"{grounding}\n\n{prompt_style(profile, blueprint)}"


def _code_placement(blueprint: QuestionBlueprint | None) -> str:
    """Where shown code goes: the legacy ``code`` field, or a blueprint's code stimulus."""
    if blueprint is None:
        return (
            "When the question type has a `code` field, the student sees that code\n"
            "under the prompt: put the code only there and never repeat it in the prompt."
        )
    if blueprint.stimulus == "code":
        return (
            "The student sees the code in `stimulus` under the prompt: put the code only\n"
            "there and never repeat it in the prompt."
        )
    return "This question has no code field: any code the student reads goes in the prompt."


def runtime_libraries() -> str:
    """What code may import: the runner's packages come from ``EXECUTOR_PACKAGES``.

    Code that imports anything else fails validation, so the generator is told up front.
    """
    from app.config import get_settings

    packages = get_settings().executor_packages
    if not packages:
        return "Code may import only the Python standard library."
    text = (
        f"Code may import only the Python standard library and {', '.join(packages)}. "
        "It runs in an empty folder with no files and no network, so build any data "
        "inline (for example a literal list, dict or io.StringIO) rather than reading a file."
    )
    if "matplotlib" in packages:
        text += (
            " Plots cannot be seen or graded: when code plots, the answer must rest on "
            "printed values, not on the figure."
        )
    return text


def prompt_style(profile: SubjectProfile, blueprint: QuestionBlueprint | None = None) -> str:
    """What each student-facing field returns, how the app renders it, and how to write it.

    Every field the student reads (prompt, options, explanation) goes through one Markdown
    renderer (the frontend's ``PromptText``), so the model is told what that renderer shows
    and what it prints raw. Code and LaTeX wording is added only for courses whose question
    types need it, so a history course is never told about either.
    """
    has_code = profile.has_code_types
    if blueprint is None:
        has_math = bool(MATH_TYPES & profile.type_ids)
        has_options = "multiple_choice" in profile.type_ids
    else:
        has_math = blueprint.response in MATH_RESPONSES
        has_options = blueprint.response in OPTION_RESPONSES

    shows = [
        "paragraphs and line breaks",
        "- bullet and 1. numbered lists",
        "Markdown tables",
        "> blockquotes",
    ]
    if has_code:
        shows.append("`inline code` and fenced ``` code blocks")
    if has_math:
        shows.append("math written in LaTeX as $...$ inline or $$...$$ on its own line")
    raw = "headings, bold, HTML, images, or diagram and chart source (such as Mermaid)"
    if has_math:
        raw += ", and \\( \\) or \\[ \\] math"
    renderer = (
        "Every text field the student reads is rendered by one Markdown renderer. "
        f"It shows {'; '.join(shows)}. It does not render {raw}: the student sees them as "
        "raw text, so never use them. Write a dollar amount as \\$5. "
        + _figure_placement(blueprint)
    ).rstrip()

    prompt_rules = [
        "State the task in one short sentence and ask one thing.",
        "If the question needs a scenario, data, or a passage, give it in its own paragraph "
        "before the task: data as a Markdown table, a quoted source as a > blockquote.",
        "If the task has several requirements, list them as - bullets after the task; "
        "otherwise do not use bullets.",
        "Do not restate what the answer options or answer area already show.",
    ]
    if has_code:
        prompt_rules.append(
            "Put identifiers, literal values, and expressions in `backticks`. "
            + (
                "When the type has no separate code field, put a multi-line snippet in a "
                "fenced ```python block."
                if blueprint is None or blueprint.stimulus != "code"
                else "Never repeat the code from `stimulus` in the prompt."
            )
        )
    if has_math:
        prompt_rules.append("Write formulas, variables, and units as $...$ math.")

    fields = [
        _field(
            "prompt",
            "the question the student reads.",
            "above the answer area, rendered as Markdown.",
            prompt_rules,
        )
    ]
    if has_options:
        option_shown = (
            "each as one answer choice, rendered as Markdown. After you return them the "
            "options are shuffled and labelled A, B, C, D by the app."
        )
        if has_code:
            option_shown += (
                " An option with a line break is shown as plain monospace code, without Markdown."
            )
        fields.append(
            _field(
                "options",
                "the answer choices (multiple choice only)."
                if blueprint is None
                else "the answer choices.",
                option_shown,
                [],
            )
        )
    explanation_returns = "why the answer is correct" + (
        "; for multiple choice, also why each other option is wrong." if has_options else "."
    )
    explanation_rules: list[str] = []
    if has_options:
        # The shuffle rewrites only "Option B" / "(B)" forms (schemas._LETTER_REFERENCE).
        explanation_rules.append(
            "Name an option only as Option A, Option B, Option C, Option D, lettered in the "
            "order you return the options; the app rewrites these to the shuffled letters. "
            "Never name an option by number, and never by a bare letter such as 'A:'."
        )
    fields.append(
        _field(
            "explanation",
            explanation_returns,
            "to the student after they answer, rendered as Markdown.",
            explanation_rules,
        )
    )
    return f"{renderer}\n\n" + "\n\n".join(fields)


def _figure_placement(blueprint: QuestionBlueprint | None) -> str:
    """Where a picture goes: the legacy ``figure`` field, or a blueprint's drawn stimulus.

    A blueprint with a text or code stimulus is told nothing about pictures."""
    if blueprint is None:
        return (
            "When a question has a figure, put it only in the `figure` field; the app draws "
            "it separately."
        )
    kind = DRAWN_STIMULI.get(blueprint.stimulus)
    if kind is None:
        return ""
    if blueprint.stimulus == "svg":
        return "The program draws the figure; never describe or draw it in a text field."
    return (
        f"Put the {kind} only in `stimulus`; the app draws it separately, so its source never "
        "goes in a text field."
    )


def _field(name: str, returns: str, shown: str, rules: list[str]) -> str:
    """One field's block: what to return, how the app shows it, and any rules for writing it."""
    lines = [f"{name}", f"- Return: {returns}", f"- Shown: {shown}"]
    if rules:
        lines += ["- Write it so:", *(f"  - {rule}" for rule in rules)]
    return "\n".join(lines)


COMMON_SYSTEM = common_system(PYTHON_PROFILE)

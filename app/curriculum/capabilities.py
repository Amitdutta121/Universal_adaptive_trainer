"""The boundary of what the app can teach and check, for any course (ADR-077).

The curriculum drafter and the course agent are both given :func:`capabilities_text`. It says
that new tutorial recipes and question styles can be drafted for any course at any time, and
names the fixed parts every recipe and style is built from -- which is the boundary nothing
drafted can cross. A subtopic belongs in a curriculum when some recipe could teach it and some
style could check it, whether or not that recipe and style exist yet; a course's parts outside
the boundary are listed as out of scope instead.

Every list is read from the live catalogue (tutorial renderers and tools, and the question
blueprints of ``app.assessment.blueprints`` whose grader this install has), so the boundary moves
when a new blueprint or renderer ships. Nothing here names a subject.
"""

from __future__ import annotations

from app.domain.enums import TutorialRenderer

#: How each tutorial renderer teaches. A renderer added to the enum without a line here is
#: described by its name, so the boundary never silently leaves it out.
_RENDERER_TEXT: dict[str, str] = {
    "markdown": "a written explanation or worked example (text, formulas, code)",
    "mermaid": "a diagram (flowchart, state machine, tree, sequence, timeline)",
    "chartjs": "a chart of numbers (bar, line, pie, scatter)",
    "html": (
        "a small self-contained interactive page (sliders, step-through animations, "
        "clickable models); it runs with no network and no outside software"
    ),
    "video_clip": "a clip of the course's own lecture video",
}

#: Parts a recipe can add to a block (``app.tutorials.schema.RecipeTool``).
_TOOL_TEXT = ("a step-by-step trace of a real Python run",)

#: How each blueprint group is headed in the boundary, in this order (ADR-086).
_GROUP_TEXT: dict[str, str] = {
    "quick": "Quick checks",
    "maths": "Calculations and expressions",
    "code": "Code and execution",
    "visual": "Visual and data (the student reads a diagram, chart or table)",
    "programmatic": (
        "Programmatic (a program computes many copies with fresh data, so every key is "
        "computed, never typed)"
    ),
}

_HOW: dict[str, str] = {
    "multiple_choice": "picks one option",
    "multiple_select": "picks every correct option",
    "true_false": "answers true or false",
    "short_text": "types a short exact answer",
    "numeric": "gives a number, with its unit when it has one",
    "equation": "writes an expression, marked by equivalence",
    "ordering": "puts blocks in order",
    "code_editor": "writes Python code, run against hidden tests",
}


def blueprint_lines() -> list[str]:
    """``group:`` headings, each followed by ``label: how the student answers; what is
    verified`` for every blueprint this install can offer, in catalog order."""
    from app.assessment.blueprints import offerable_blueprints

    by_group: dict[str, list[str]] = {}
    for blueprint in offerable_blueprints():
        how = _HOW.get(blueprint.response, blueprint.response.replace("_", " "))
        by_group.setdefault(blueprint.group, []).append(
            f"{blueprint.label} (the student {how}): {blueprint.verified_by}"
        )
    lines = []
    for group, heading in _GROUP_TEXT.items():
        if group in by_group:
            lines.append(f"- {heading}:")
            lines.extend(f"  - {line}" for line in by_group[group])
    return lines


def outside_lines() -> list[str]:
    """What no recipe or style can do, whatever is drafted."""
    return [
        "work done in outside software: installing or configuring tools, using an application, "
        "editor, lab instrument or engine, version control, building or deploying a project",
        "physical or practical skills, live performances, demos, projects, presentations and "
        "anything else a person has to watch or mark",
        "written answers in the student's own words: essays, explanations, proofs",
        "running code in any language other than Python: code in another language can be "
        "shown as pseudocode or asked about conceptually, but never run or marked by running",
    ]


def capabilities_text() -> str:
    """The boundary, as one block of a prompt: the curriculum drafter, the course designer
    and the agent all read it. Every question style is one registered blueprint."""
    teaches = [
        _RENDERER_TEXT.get(renderer.value, renderer.value.replace("_", " "))
        for renderer in TutorialRenderer
    ] + list(_TOOL_TEXT)
    bullets = lambda lines: "\n".join(f"- {line}" for line in lines)  # noqa: E731
    blueprints = "\n".join(blueprint_lines())
    return (
        "## What can be made for a course\n"
        "New tutorial recipes (ways of teaching a subtopic) and question styles (ways of asking "
        "about it) can be drafted at any time, in the course's own subject and words, so a "
        "subtopic does not need an existing recipe or style to belong in the curriculum. Every "
        "recipe and style is built from fixed parts, and nothing drafted can go beyond them.\n\n"
        "A recipe teaches with tutorial blocks written from the course's material, each one of:\n"
        f"{bullets(teaches)}\n\n"
        "A style asks with exactly one of these question blueprints, each verified "
        "deterministically as stated:\n"
        f"{blueprints}\n\n"
        "Outside the boundary, whatever is drafted:\n"
        f"{bullets(outside_lines())}\n\n"
        "So a subtopic belongs in the curriculum when some recipe could teach it and some style "
        "could check it, whether or not they exist yet: a concept, a fact, a reasoning step, a "
        "calculation, reading or tracing an example, a structure or process to read, or Python "
        "code. The understanding behind a hands-on activity can be a subtopic; doing the "
        "activity cannot. Parts of a course outside the boundary are listed as out of scope, "
        "not made into subtopics."
    )

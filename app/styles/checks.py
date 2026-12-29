"""The checks every style must pass before it ships (Task 17; run by ``tests/test_styles.py``).

A blueprint style's example (ADR-086) is read through its blueprint's ``compose_draft_model``,
exactly as a generated draft is, and the resulting ``content`` goes through the same
deterministic stages a generated blueprint question passes (stimulus, response + gradable,
cross-checks; ``app.validation.blueprint_checks.content_checks``). A legacy style's example is
turned into the stored ``content`` of a question of its type and put through that type's own
``authoring_checks`` and its grader's ``check_spec``. Either way a style card can never show an
example the product would reject.
Library-wide: ids are namespaced and unique, and ``styles/ids.lock`` keeps every id ever shipped,
because questions and approved setups store them.

Every check returns problems as plain sentences naming the style (and example), never raises.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol

from pydantic import ValidationError

from app.assessment.specs import Unmarkable
from app.domain.enums import QuestionType
from app.figures.schema import figure_problems
from app.styles.schema import ExampleQuestion, QuestionStyle
from app.validation.runner import LocalCodeRunner
from graders import SpecError, get_grader

#: ``<prefix>.<name>``: one prefix per subject (``py``), a snake_case name.
ID_PATTERN = re.compile(r"^[a-z][a-z0-9]*\.[a-z][a-z0-9_]*$")


class HasId(Protocol):
    """A style or a tutorial recipe: anything the id checks look at."""

    @property
    def id(self) -> str: ...


_EXECUTABLE = {QuestionType.CODE_COMPLETION, QuestionType.DEBUGGING, QuestionType.CODING}
#: Types whose example fields map onto content by hand below. Every other type's example
#: carries its answer key in ``answer_fields``, read through the type's own ``draft_model``.
HAND_MAPPED_TYPES = {
    QuestionType.MULTIPLE_CHOICE,
    QuestionType.TRUE_FALSE,
    QuestionType.OUTPUT_PREDICTION,
    QuestionType.PARSONS,
    *_EXECUTABLE,
}
#: A draft model needs a topic; an example has none, and these never reach the content.
_TAXONOMY = {"topic_id": 0, "subtopic_ids": [0]}


def _typed_content(kind: QuestionType, content: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """``content`` as a generated question of ``kind`` stores it, and why it does not fit.

    Read through the type's ``draft_model`` exactly as a generated draft is, so its defaults
    (a numeric answer's tolerance) are filled. When it does not validate, ``content`` comes
    back as given, with the reasons.
    """
    from app.question_types import get_type

    model = get_type(kind).draft_model
    unknown = sorted(set(content) - set(model.model_fields) - {"figure"})
    problems = [f"answer_fields.{name} is not a {kind.value} field" for name in unknown]
    fields = {k: v for k, v in content.items() if k != "figure" and k not in unknown}
    try:
        draft = model.model_validate({**fields, **_TAXONOMY})
    except ValidationError as error:
        for item in error.errors():
            where = ".".join(str(part) for part in item["loc"]) or "answer_fields"
            # The example's ``answer`` (in words) is the content's explanation.
            renamed = {"prompt": "prompt", "explanation": "answer"}
            where = renamed.get(where, f"answer_fields.{where}")
            problems.append(f"{where}: {item['msg']}")
        return content, problems
    typed = {k: v for k, v in draft.model_dump(mode="json").items() if k not in _TAXONOMY}
    if "figure" in content:
        typed["figure"] = content["figure"]
    return typed, problems


def example_content(style: QuestionStyle, example: ExampleQuestion) -> dict[str, Any]:
    """The stored ``content`` a question of the style's type would have for this example.

    Examples carry no separate explanation; the answer key in words stands in for it.
    """
    return _example_content(style, example)[0]


def _example_content(
    style: QuestionStyle, example: ExampleQuestion
) -> tuple[dict[str, Any], list[str]]:
    """:func:`example_content`, and why the example's ``answer_fields`` do not fit its type."""
    kind = style.question_type
    content: dict[str, Any] = {"prompt": example.prompt, "explanation": example.answer}
    if example.figure is not None:
        content["figure"] = example.figure.model_dump(mode="json")
    if kind is QuestionType.MULTIPLE_CHOICE:
        content["options"] = [option.text for option in example.options]
        correct = [n for n, option in enumerate(example.options) if option.correct]
        content["correct_option_index"] = correct[0] if len(correct) == 1 else None
    elif kind is QuestionType.TRUE_FALSE:
        correct = [option.text.strip().lower() for option in example.options if option.correct]
        content["correct_answer"] = (
            {"true": True, "false": False}.get(correct[0]) if correct else None
        )
    elif kind is QuestionType.OUTPUT_PREDICTION:
        content["code"] = example.code
        content["expected_output"] = example.answer
    elif kind is QuestionType.PARSONS:
        content["blocks"] = [
            {"id": str(n), "text": line.strip(), "indent": (len(line) - len(line.lstrip())) // 4}
            for n, line in enumerate(example.lines)
        ]
        content["correct_order"] = [str(n) for n in range(len(example.lines))]
    elif kind in _EXECUTABLE:
        if kind is not QuestionType.CODING:
            content["code"] = example.code
        content["reference_solution"] = example.solution
        content["tests"] = [case.model_dump(by_alias=True) for case in example.test_cases]
    if kind in HAND_MAPPED_TYPES:
        if example.answer_fields:
            return content, [
                f"a {kind.value} example keeps its answer in options, code, lines or solution, "
                "not answer_fields"
            ]
        return content, []
    return _typed_content(kind, {**content, **example.answer_fields})


#: Parses an ``svg`` blueprint's example, which carries no stimulus (a program draws it when
#: questions are generated); never stored, and stage 2 is skipped for it.
_SVG_PLACEHOLDER = {"kind": "svg", "file": "example.svg", "alt": "drawn when generated"}
_BLUEPRINT_OWN_FIELDS = {"prompt", "stimulus", "explanation", "topic_id", "subtopic_ids"}


def blueprint_example_content(
    blueprint_id: str, example: ExampleQuestion
) -> tuple[dict[str, Any], list[str]]:
    """``content`` as a generated question of the blueprint stores it, and why the example
    does not fit the blueprint's ``compose_draft_model`` (``[]`` when it does).

    Read through that model exactly as a generated draft is, so its defaults (a numeric
    tolerance, a short answer's normalizer) are filled. The explanation is ``explanation``, or
    ``answer`` when that is empty.
    """
    from app.assessment.blueprints import carries_stimulus, compose_draft_model, get_blueprint

    blueprint = get_blueprint(blueprint_id)
    model = compose_draft_model(blueprint)
    allowed = set(model.model_fields) - _BLUEPRINT_OWN_FIELDS
    problems = [
        f"answer_fields.{name} is not a {blueprint_id} response field"
        for name in sorted(set(example.answer_fields) - allowed)
    ]
    fields = {k: v for k, v in example.answer_fields.items() if k in allowed}
    raw: dict[str, Any] = {
        **fields,
        "prompt": example.prompt,
        "explanation": example.explanation.strip() or (example.answer or ""),
        **_TAXONOMY,
    }
    svg = blueprint.stimulus == "svg"
    if example.figure is not None:
        problems.append("a blueprint example carries a stimulus, not a figure")
    if svg:
        if example.stimulus is not None:
            problems.append(
                "an svg blueprint's stimulus is drawn when questions are generated; "
                "examples carry none"
            )
        if carries_stimulus(blueprint):
            raw["stimulus"] = _SVG_PLACEHOLDER
    elif not carries_stimulus(blueprint):
        if example.stimulus is not None:
            problems.append(f"a {blueprint_id} question shows no stimulus; remove it")
    elif example.stimulus is None:
        problems.append(f"a {blueprint_id} example needs a {blueprint.stimulus} stimulus")
    else:
        raw["stimulus"] = example.stimulus.model_dump(mode="json")
    try:
        draft = model.model_validate(raw)
    except ValidationError as error:
        for item in error.errors():
            loc = [str(part) for part in item["loc"]]
            head = loc[0] if loc else ""
            where = (
                ".".join(loc)
                if head in ("prompt", "stimulus", "explanation") or not head
                else "answer_fields." + ".".join(loc)
            )
            problems.append(f"{where or 'answer_fields'}: {item['msg']}")
        content = {k: v for k, v in raw.items() if k not in _TAXONOMY}
        return content, problems
    content = {k: v for k, v in draft.model_dump(mode="json").items() if k not in _TAXONOMY}
    if svg:
        content.pop("stimulus", None)
    return content, problems


def check_blueprint_example(blueprint_id: str, example: ExampleQuestion, where: str) -> list[str]:
    """Problems with one blueprint example: its draft model, then the blueprint validator's
    stimulus, response, gradable and cross-check stages (a programmatic blueprint's example is
    one static copy; no ``generate(seed)`` program is needed on the card)."""
    from app.assessment.blueprints import BLUEPRINTS_BY_ID
    from app.validation.blueprint_checks import content_checks

    blueprint = BLUEPRINTS_BY_ID.get(blueprint_id)
    if blueprint is None:
        return [f"{where}: blueprint {blueprint_id!r} is not registered"]
    content, field_problems = blueprint_example_content(blueprint_id, example)
    problems = [f"{where}: {problem}" for problem in field_problems]
    if field_problems:
        return problems
    for check in content_checks(blueprint, content, with_stimulus=blueprint.stimulus != "svg"):
        if not check.passed:
            detail = f" ({check.evidence})" if check.evidence else ""
            problems.append(f"{where}: fails '{check.name}'{detail}")
    return problems


def check_example(
    style: QuestionStyle, index: int, runner: LocalCodeRunner | None = None
) -> list[str]:
    """Problems with one example: a blueprint style's through :func:`check_blueprint_example`;
    a legacy style's through its type's authoring checks, then its grader's spec check."""
    example = style.examples[index]
    where = f"{style.id} example {index + 1}"
    if style.blueprint_id is not None:
        return check_blueprint_example(style.blueprint_id, example, where)
    from app.question_types import get_type

    problems: list[str] = []
    if style.question_type in _EXECUTABLE:
        if example.solution is None or not example.test_cases:
            return [
                f"{where}: a {style.question_type.value} example needs a solution and test_cases"
            ]
        if example.tests != len(example.test_cases):
            problems.append(
                f"{where}: tests is {example.tests} "
                f"but there are {len(example.test_cases)} test_cases"
            )
    try:
        module = get_type(style.question_type)
    except KeyError:
        return [f"{where}: question type {style.question_type.value} has no module"]
    problems += [f"{where}: {problem}" for problem in example_figure_problems(style, example)]
    content, field_problems = _example_content(style, example)
    problems += [f"{where}: {problem}" for problem in field_problems]
    for check in module.authoring_checks(content, runner or LocalCodeRunner()):
        if not check.passed:
            detail = f" ({check.evidence})" if check.evidence else ""
            problems.append(f"{where}: fails '{check.name}'{detail}")
    try:
        plan = module.grading_plan(content, None)
        issues = get_grader(plan.capability).check_spec(plan.spec)
    except (Unmarkable, SpecError) as error:
        problems.append(f"{where}: cannot be graded: {error}")
    else:
        problems.extend(f"{where}: grader says {issue.code}: {issue.message}" for issue in issues)
    return problems


def example_figure_problems(style: QuestionStyle, example: ExampleQuestion) -> list[str]:
    """Why an example's figure does not fit its style, or cannot be drawn; ``[]`` if fine.

    A diagram or chart style's examples each show that kind of figure, drawable
    (:func:`app.figures.figure_problems`). A computed figure is drawn by a program when
    questions are generated, so its examples carry none; neither does a style without a figure.
    """
    figure = example.figure
    if style.figure in ("diagram", "chart"):
        if figure is None:
            return [f"a {style.figure} style's example needs a {style.figure} figure"]
        if figure.kind != style.figure:
            return [f"the figure is a {figure.kind}, but the style asks for a {style.figure}"]
        return [f"figure: {problem}" for problem in figure_problems(figure)]
    if figure is None:
        return []
    if style.figure == "computed":
        return ["a computed figure is drawn when questions are generated; examples carry none"]
    return [f"the style has no figure, so its examples carry none (found a {figure.kind})"]


def check_ids(libraries: Mapping[str, Sequence[HasId]]) -> list[str]:
    """Ids match ``<prefix>.<name>``, one prefix per subject, no id or prefix shared."""
    problems: list[str] = []
    owner: dict[str, str] = {}
    prefix_owner: dict[str, str] = {}
    for subject, styles in libraries.items():
        prefixes = set()
        for style in styles:
            if not ID_PATTERN.match(style.id):
                problems.append(
                    f"{subject}/{style.id}: id must look like '<prefix>.<snake_case_name>'"
                )
                continue
            if style.id in owner:
                problems.append(f"{style.id}: duplicate id, in {owner[style.id]} and {subject}")
            owner.setdefault(style.id, subject)
            prefixes.add(style.id.split(".", 1)[0])
        if len(prefixes) > 1:
            problems.append(f"{subject}: ids use several prefixes ({', '.join(sorted(prefixes))})")
        for prefix in prefixes:
            if prefix_owner.setdefault(prefix, subject) != subject:
                problems.append(
                    f"{subject}: prefix '{prefix}' already belongs to {prefix_owner[prefix]}"
                )
    return problems


def read_lock(path: Path) -> list[str]:
    """The locked ids, one ``<subject>/<id>`` per line; ``#`` starts a comment."""
    lines = (
        line.split("#", 1)[0].strip() for line in path.read_text(encoding="utf-8").splitlines()
    )
    return [line for line in lines if line]


def check_lock(
    libraries: Mapping[str, Sequence[HasId]],
    locked: Iterable[str],
    *,
    lock: str = "styles/ids.lock",
    noun: str = "style",
) -> list[str]:
    """Every locked id still ships; every shipped id is locked.

    Also run over the tutorial recipes (``recipes/ids.lock``), which follow the same rule.
    """
    shipped = {f"{subject}/{item.id}" for subject, items in libraries.items() for item in items}
    locked = set(locked)
    problems = [
        f"{entry}: in {lock} but its {noun} file is gone. Ids are stored, so a {noun} is never "
        f"removed or renamed: restore the file (a new id is a new {noun})"
        for entry in sorted(locked - shipped)
    ]
    problems.extend(
        f"{entry}: new {noun} id not in {lock}; add the line '{entry}' to it"
        for entry in sorted(shipped - locked)
    )
    return problems

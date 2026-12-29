"""Deterministic stimulus checks (ADR-086, stage 2): can this stimulus be shown as stored?

Each ``*_problems`` function returns why a stimulus cannot be shown, as plain sentences, or
``[]``. :func:`stimulus_checks` turns that into the one check the validator records for a
question's ``content["stimulus"]``. The Mermaid and chart rules moved here from
``app.figures.schema`` unchanged.
"""

from __future__ import annotations

import ast
import re
from typing import Any

from pydantic import ValidationError

from app.domain.questions import QuestionCheck
from app.stimuli.schema import (
    FIGURE_KEY,
    MERMAID_KINDS,
    STIMULUS_MODELS,
    AnyStimulus,
    ChartSpec,
    ChartStimulus,
    CodeStimulus,
    DiagramStimulus,
    SvgStimulus,
    TableStimulus,
    XYPoint,
)

#: A flowchart line that starts with quoted text, or an edge pointing at quoted text.
_QUOTED_NODE_ID = re.compile(r'^\s*"|-->\s*"|---\s*"', re.M)
#: ``[`` or ``{`` opening an unquoted label that has a parenthesis before it closes.
_UNQUOTED_PARENS = re.compile(r'[\[{](?![("\[{])[^\]}"\n]*[()]')
#: Mermaid directives that reach outside the diagram: links, callbacks, init overrides.
_MERMAID_FORBIDDEN = re.compile(r"^\s*(click|%%\{)|javascript:|<script", re.IGNORECASE | re.M)


def mermaid_problems(source: str) -> list[str]:
    """Why ``source`` cannot be drawn safely as a Mermaid diagram; ``[]`` if it can."""
    source = source.strip()
    problems: list[str] = []
    first = source.split(None, 1)[0] if source else ""
    if first not in MERMAID_KINDS:
        problems.append(
            f"the diagram must start with a Mermaid diagram type ({', '.join(MERMAID_KINDS)})"
        )
    if _MERMAID_FORBIDDEN.search(source):
        problems.append("the diagram may not use click, init directives, links or scripts")
    if '\\"' in source:
        # Mermaid has no backslash escapes: A["\"x\""] does not parse, and the reader
        # would see the source instead of the diagram.
        problems.append(
            'labels may not contain \\" (Mermaid has no escapes); write A["label"], '
            "and #quot; for a quote inside a label"
        )
    if first in ("flowchart", "graph"):
        # Two mistakes models make that do not parse: quoted text used as a node id, and
        # parentheses in a label left outside quotes (A[do x (y)]).
        if _QUOTED_NODE_ID.search(source):
            problems.append(
                'a node needs a plain id before its quoted text, like A["text"]; edges join '
                "ids (A --> B), not quoted text"
            )
        if "\\n" in source:
            problems.append("a line break inside a label is <br>, not \\n")
        if _UNQUOTED_PARENS.search(source):
            problems.append(
                'a label with parentheses must be in double quotes, like A["f(x)"] or '
                'B{"x > f(1)?"}'
            )
    return problems


def chart_problems(chart: ChartSpec) -> list[str]:
    """Why ``chart`` cannot be drawn; ``[]`` if it can."""
    problems: list[str] = []
    labels = chart.data.labels
    for dataset in chart.data.datasets:
        name = f"dataset '{dataset.label}'"
        points = all(isinstance(point, XYPoint) for point in dataset.data)
        if chart.type == "scatter":
            if not points:
                problems.append(f"{name}: a scatter chart needs {{x, y}} points")
        elif points:
            problems.append(f"{name}: a {chart.type} chart needs one number per label")
        elif len(dataset.data) != len(labels):
            problems.append(
                f"{name} has {len(dataset.data)} values but the chart has {len(labels)} labels"
            )
    return problems


def table_problems(table: TableStimulus) -> list[str]:
    """Why ``table`` is not a readable rectangular table; ``[]`` if it is."""
    problems: list[str] = []
    blank = [index for index, column in enumerate(table.columns) if not column.strip()]
    if blank:
        problems.append(f"column header(s) {blank} are blank; every column needs a header")
    width = len(table.columns)
    for index, row in enumerate(table.rows):
        if len(row) != width:
            problems.append(f"row {index} has {len(row)} cells but the table has {width} columns")
    return problems


def code_problems(code: CodeStimulus) -> list[str]:
    """Why ``code`` cannot be shown as runnable source; ``[]`` if it can.

    Only ``python`` is parsed; other languages are displayed as written.
    """
    if not code.source.strip():
        return ["the code is blank"]
    if code.language == "python":
        try:
            ast.parse(code.source)
        except (SyntaxError, ValueError) as error:
            return [f"the code does not parse: {error}"]
    return []


def svg_problems(svg: SvgStimulus) -> list[str]:
    if not FIGURE_KEY.match(svg.file):
        return ["the SVG stimulus's file is not a stored figure key"]
    return []


def problems_of(stimulus: AnyStimulus) -> list[str]:
    """Why a parsed stimulus cannot be shown; ``[]`` if it can."""
    if isinstance(stimulus, CodeStimulus):
        return code_problems(stimulus)
    if isinstance(stimulus, DiagramStimulus):
        return mermaid_problems(stimulus.source)
    if isinstance(stimulus, ChartStimulus):
        return chart_problems(stimulus.chart)
    if isinstance(stimulus, TableStimulus):
        return table_problems(stimulus)
    return svg_problems(stimulus)


def stimulus_problems(raw: Any, kind: str) -> list[str]:
    """Why ``raw`` is not a showable stimulus of ``kind``; ``[]`` if it is.

    ``kind == "none"`` means the question must carry no stimulus.
    """
    if kind == "none":
        return [] if raw is None else ["this question takes no stimulus, but one is stored"]
    model = STIMULUS_MODELS.get(kind)
    if model is None:
        return [f"unknown stimulus kind {kind!r}"]
    if raw is None:
        return [f"a {kind} stimulus is required"]
    try:
        stimulus = model.model_validate(raw)
    except ValidationError as error:
        return [
            f"field '{'.'.join(str(part) for part in problem['loc'])}': {problem['msg']}"
            for problem in error.errors()
        ]
    return problems_of(stimulus)


def stimulus_checks(kind: str, content: dict) -> list[QuestionCheck]:
    """The stage-2 check for ``content["stimulus"]`` against the blueprint's ``kind``."""
    problems = stimulus_problems(content.get("stimulus"), kind)
    return [
        QuestionCheck(
            name=f"stimulus_{kind}_valid",
            passed=not problems,
            detail=f"Stimulus ({kind}) can be shown",
            evidence="; ".join(problems) if problems else None,
        )
    ]

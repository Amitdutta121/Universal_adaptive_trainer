"""A stimulus as plain text, and as a student may see it (ADR-086).

Dedup, the blind solver and the judges are text-only. They read a stimulus through
:func:`stimulus_as_text`: its kind, caption and ``alt``, plus what it is drawn from (the code,
the Mermaid source, the chart's values, the table's cells). An SVG is a file, so only its
``alt`` and caption are given. The output is deterministic, so dedup hashes stay stable.

:func:`stimulus_student_view` is the whitelist a student payload may carry: the validated
stimulus's own display fields and nothing else from ``content``.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from app.stimuli.checks import problems_of
from app.stimuli.schema import (
    ChartStimulus,
    CodeStimulus,
    DiagramStimulus,
    TableStimulus,
    XYPoint,
    parse_stimulus,
)


def _number(value: float) -> str:
    """``42.0`` as ``42``; other floats in full (``repr``), never rounded."""
    return str(int(value)) if float(value).is_integer() else repr(float(value))


def _chart_lines(stimulus: ChartStimulus) -> list[str]:
    chart = stimulus.chart
    lines = [f"Chart type: {chart.type}"]
    if chart.x_title:
        lines.append(f"X axis: {chart.x_title}")
    if chart.y_title:
        lines.append(f"Y axis: {chart.y_title}")
    labels = chart.data.labels
    if labels:
        lines.append("Labels: " + ", ".join(labels))
    for dataset in chart.data.datasets:
        xy = [point for point in dataset.data if isinstance(point, XYPoint)]
        numbers = [point for point in dataset.data if not isinstance(point, XYPoint)]
        if xy:
            values = ", ".join(f"({_number(p.x)}, {_number(p.y)})" for p in xy)
        elif len(numbers) == len(labels):
            values = ", ".join(
                f"{label} = {_number(value)}" for label, value in zip(labels, numbers, strict=True)
            )
        else:
            values = ", ".join(_number(value) for value in numbers)
        lines.append(f'Series "{dataset.label}": {values}')
    return lines


def _table_lines(stimulus: TableStimulus) -> list[str]:
    lines = ["| " + " | ".join(stimulus.columns) + " |"]
    lines.append("|" + "---|" * len(stimulus.columns))
    lines.extend("| " + " | ".join(row) + " |" for row in stimulus.rows)
    return lines


def stimulus_as_text(raw: Any) -> str:
    """``raw`` (a question's ``content["stimulus"]``) as plain text; ``""`` when there is none.

    A stimulus that does not parse is given as its sorted JSON, so a broken one still reaches
    the readers instead of disappearing.
    """
    if raw is None:
        return ""
    try:
        stimulus = parse_stimulus(raw)
    except ValidationError:
        return "Stimulus (unreadable): " + json.dumps(raw, sort_keys=True, default=str)
    if isinstance(stimulus, CodeStimulus):
        return f"Code ({stimulus.language}):\n{stimulus.source.rstrip()}"
    head = stimulus.kind.title()
    lines = [f"{head}: {stimulus.caption}" if stimulus.caption else head]
    lines.append(f"Alt text: {stimulus.alt}")
    if isinstance(stimulus, DiagramStimulus):
        lines.append("Mermaid source:")
        lines.append(stimulus.source.strip())
    elif isinstance(stimulus, ChartStimulus):
        lines.extend(_chart_lines(stimulus))
    elif isinstance(stimulus, TableStimulus):
        lines.extend(_table_lines(stimulus))
    return "\n".join(lines)


def stimulus_student_view(raw: Any) -> dict[str, Any] | None:
    """The stimulus as a student may see it, or ``None`` when there is none or it cannot be
    shown. Only the validated model's fields: nothing else from ``content``."""
    if raw is None:
        return None
    try:
        stimulus = parse_stimulus(raw)
    except ValidationError:
        return None
    if problems_of(stimulus):
        return None
    return stimulus.model_dump(mode="json")

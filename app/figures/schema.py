"""The figure contract (ADR-080), frozen after fig1.

A figure is an optional ``figure`` on any question's ``content``. It is something the student
reads, never an answer: grading does not look at it. Every figure has a required ``alt``, the
text a screen reader reads and the only view of a computed figure a text-only judge gets.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, field_validator

# Moved to ``app.stimuli`` (ADR-086); re-exported here until the figure path is retired.
from app.stimuli.checks import chart_problems as _chart_problems
from app.stimuli.checks import mermaid_problems
from app.stimuli.schema import (
    FIGURE_KEY,
    MERMAID_KINDS,
    ChartData,
    ChartDataset,
    ChartSpec,
    XYPoint,
    quote_mermaid_labels,
)

__all__ = [
    "FIGURE_KEY",
    "MERMAID_KINDS",
    "ChartData",
    "ChartDataset",
    "ChartFigure",
    "ChartSpec",
    "ComputedFigure",
    "DiagramFigure",
    "Figure",
    "XYPoint",
    "figure_problems",
    "mermaid_problems",
    "parse_figure",
    "quote_mermaid_labels",
]


class _FigureBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: The text alternative: what the figure shows, in words.
    alt: str = Field(min_length=1, pattern=r"\S")
    caption: str = ""


class DiagramFigure(_FigureBase):
    kind: Literal["diagram"]
    #: Mermaid source. The frontend renders it with ``securityLevel: "strict"``.
    source: str = Field(min_length=1)

    @field_validator("source")
    @classmethod
    def _quote_labels(cls, source: str) -> str:
        return quote_mermaid_labels(source)


class ChartFigure(_FigureBase):
    kind: Literal["chart"]
    chart: ChartSpec


class ComputedFigure(_FigureBase):
    kind: Literal["computed"]
    #: Storage key of the SVG file, never the SVG text (ADR-080 decision 4).
    file: str = Field(min_length=1)


Figure = Annotated[DiagramFigure | ChartFigure | ComputedFigure, Field(discriminator="kind")]

_FIGURE_ADAPTER: TypeAdapter[DiagramFigure | ChartFigure | ComputedFigure] = TypeAdapter(Figure)


def parse_figure(raw: Any) -> DiagramFigure | ChartFigure | ComputedFigure:
    """The figure in ``raw``. Raises ``pydantic.ValidationError`` when it is not one."""
    return _FIGURE_ADAPTER.validate_python(raw)


def figure_problems(figure: Any) -> list[str]:
    """Why ``figure`` cannot be shown, as plain sentences; ``[]`` if it can.

    Accepts a parsed figure or its raw dict.
    """
    if isinstance(figure, DiagramFigure | ChartFigure | ComputedFigure):
        parsed = figure
    else:
        try:
            parsed = parse_figure(figure)
        except ValidationError as exc:
            return [
                f"field '{'.'.join(str(part) for part in error['loc'])}': {error['msg']}"
                for error in exc.errors()
            ]
    if isinstance(parsed, DiagramFigure):
        return mermaid_problems(parsed.source)
    if isinstance(parsed, ChartFigure):
        return _chart_problems(parsed.chart)
    if not FIGURE_KEY.match(parsed.file):
        return ["the computed figure's file is not a stored figure key"]
    return []

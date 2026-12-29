"""The stimulus contract (ADR-086), frozen in bp1.

A stimulus is what the student reads alongside a question's ``prompt``: code, a Mermaid
diagram, a Chart.js chart, a rectangular table, or a stored SVG file. It is never an answer:
grading does not look at it. Every visual stimulus has a required ``alt``, the text a screen
reader reads and the only view of an SVG a text-only judge gets.

The chart models, Mermaid label quoting and the SVG key pattern moved here from
``app.figures.schema`` (which re-exports them).
"""

from __future__ import annotations

import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator

#: Every stimulus kind, ``"none"`` meaning "prompt text only".
StimulusKind = Literal["none", "code", "diagram", "chart", "table", "svg"]

#: An SVG stimulus's ``file``: ``<course_id>/<sha256>.svg`` (see :mod:`app.stimuli.storage`).
FIGURE_KEY = re.compile(r"^[0-9]{1,12}/[0-9a-f]{64}\.svg$")

#: First keyword of every Mermaid diagram type allowed.
MERMAID_KINDS = (
    "flowchart",
    "graph",
    "sequenceDiagram",
    "classDiagram",
    "stateDiagram",
    "stateDiagram-v2",
    "erDiagram",
    "mindmap",
    "timeline",
)

#: A flowchart node with a one-bracket box ``A[...]`` or diamond ``A{...}`` whose label is not
#: quoted. Double shapes (``[[``, ``{{``, ``[(``, ``[/``) and quoted labels are left alone.
_UNQUOTED_NODE = re.compile(
    r"(?P<id>\b[A-Za-z_][\w-]*)"
    r'(?:\[(?P<box>[^\[\]{}()/\\\n"][^\[\]{}\n"]*)\]'
    r'|\{(?P<diamond>[^{}\[\]\n"][^{}\[\]\n"]*)\})'
)


def quote_mermaid_labels(source: str) -> str:
    """``source`` with flowchart labels that hold parentheses quoted, so they parse.

    Models write ``Q1{if (x > 0)?}`` or ``A[print(x)]``; Mermaid reads the ``(`` as the start of
    another node shape and refuses the whole diagram. Quoted, the same label draws as written.
    """
    first = source.split(None, 1)[0] if source.strip() else ""
    if first not in ("flowchart", "graph"):
        return source

    def quote(match: re.Match[str]) -> str:
        box, diamond = match.group("box"), match.group("diamond")
        label = box if box is not None else diamond
        if "(" not in label and ")" not in label:
            return match.group(0)
        opening, closing = ("[", "]") if box is not None else ("{", "}")
        return f'{match.group("id")}{opening}"{label}"{closing}'

    # Mermaid refuses a space between a shape bracket and its quoted label: Check{ "x < 10?" }.
    source = _SPACED_QUOTED_LABEL.sub(r'\g<open>"\g<label>"\g<close>', source)
    return _UNQUOTED_NODE.sub(quote, source)


_SPACED_QUOTED_LABEL = re.compile(
    r'(?P<open>[\[{(])[ \t]*"(?P<label>[^"\n]*)"[ \t]*(?P<close>[\]})])'
)


# --- chart data ------------------------------------------------------------------------------


class XYPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: float
    y: float


class ChartDataset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    data: list[float] | list[XYPoint] = Field(min_length=1)


class ChartData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: One per data point; empty for a scatter chart, whose points carry their own x.
    labels: list[str] = Field(default_factory=list)
    datasets: list[ChartDataset] = Field(min_length=1)


class ChartSpec(BaseModel):
    """A Chart.js chart as data only: no callbacks, no plugins, no options beyond axis titles."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["bar", "line", "pie", "doughnut", "scatter"]
    data: ChartData
    x_title: str | None = None
    y_title: str | None = None


# --- stimuli ---------------------------------------------------------------------------------


class CodeStimulus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["code"] = "code"
    #: ``"python"`` and ``"pseudocode"`` today; other language names are displayed only.
    language: str = "python"
    source: str = Field(min_length=1)


class DiagramStimulus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["diagram"] = "diagram"
    #: Mermaid source. The frontend renders it with ``securityLevel: "strict"``.
    source: str = Field(min_length=1)
    alt: str = Field(min_length=1, pattern=r"\S")
    caption: str = ""

    @field_validator("source")
    @classmethod
    def _quote_labels(cls, source: str) -> str:
        return quote_mermaid_labels(source)


class ChartStimulus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["chart"] = "chart"
    chart: ChartSpec
    alt: str = Field(min_length=1, pattern=r"\S")
    caption: str = ""


class TableStimulus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["table"] = "table"
    columns: list[str] = Field(min_length=1)
    rows: list[list[str]] = Field(min_length=1)
    alt: str = Field(min_length=1, pattern=r"\S")
    caption: str = ""


class SvgStimulus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["svg"] = "svg"
    #: Storage key of the SVG file (``<course_id>/<sha256>.svg``), never the SVG text.
    file: str = Field(min_length=1)
    alt: str = Field(min_length=1, pattern=r"\S")
    caption: str = ""


AnyStimulus = CodeStimulus | DiagramStimulus | ChartStimulus | TableStimulus | SvgStimulus

Stimulus = Annotated[AnyStimulus, Field(discriminator="kind")]

#: The model for each kind a question can carry (``"none"`` has no model).
STIMULUS_MODELS: dict[str, type[AnyStimulus]] = {
    "code": CodeStimulus,
    "diagram": DiagramStimulus,
    "chart": ChartStimulus,
    "table": TableStimulus,
    "svg": SvgStimulus,
}

_ADAPTER: TypeAdapter[AnyStimulus] = TypeAdapter(Stimulus)


def parse_stimulus(raw: Any) -> AnyStimulus:
    """The stimulus in ``raw``. Raises ``pydantic.ValidationError`` when it is not one."""
    if isinstance(raw, BaseModel) and isinstance(raw, tuple(STIMULUS_MODELS.values())):
        return raw
    return _ADAPTER.validate_python(raw)

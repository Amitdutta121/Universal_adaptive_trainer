"""Stimuli: what a student reads alongside a question's prompt (ADR-086).

One of ``none``, ``code``, ``diagram``, ``chart``, ``table`` or ``svg``. Subject-neutral by rule
(``tests/test_stimuli.py`` scans this package). Allowed dependencies: ``app.domain``,
``app.config`` (SVG storage only), ``pydantic`` and ``graders``; never ``app.generation``,
``app.adaptive``, ``app.persistence`` or ``app.web``.
"""

from app.stimuli.checks import (
    chart_problems,
    mermaid_problems,
    problems_of,
    stimulus_checks,
    stimulus_problems,
    table_problems,
)
from app.stimuli.schema import (
    FIGURE_KEY,
    MERMAID_KINDS,
    STIMULUS_MODELS,
    AnyStimulus,
    ChartData,
    ChartDataset,
    ChartSpec,
    ChartStimulus,
    CodeStimulus,
    DiagramStimulus,
    Stimulus,
    StimulusKind,
    SvgStimulus,
    TableStimulus,
    XYPoint,
    parse_stimulus,
    quote_mermaid_labels,
)
from app.stimuli.text import stimulus_as_text, stimulus_student_view

__all__ = [
    "FIGURE_KEY",
    "MERMAID_KINDS",
    "STIMULUS_MODELS",
    "AnyStimulus",
    "ChartData",
    "ChartDataset",
    "ChartSpec",
    "ChartStimulus",
    "CodeStimulus",
    "DiagramStimulus",
    "Stimulus",
    "StimulusKind",
    "SvgStimulus",
    "TableStimulus",
    "XYPoint",
    "chart_problems",
    "mermaid_problems",
    "parse_stimulus",
    "problems_of",
    "quote_mermaid_labels",
    "stimulus_as_text",
    "stimulus_checks",
    "stimulus_problems",
    "stimulus_student_view",
    "table_problems",
]

"""Stimuli (ADR-086, bp1): the contract, the stage-2 checks, text and student views."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.stimuli import (
    STIMULUS_MODELS,
    parse_stimulus,
    stimulus_as_text,
    stimulus_checks,
    stimulus_problems,
    stimulus_student_view,
)
from app.stimuli.storage import FigureStorageError, read_svg

KEY = "7/" + "a" * 64 + ".svg"

GOOD: dict[str, dict] = {
    "code": {"kind": "code", "language": "python", "source": "x = 2\nprint(x * 3)\n"},
    "diagram": {"kind": "diagram", "source": "flowchart TD\n  A --> B", "alt": "A leads to B"},
    "chart": {
        "kind": "chart",
        "chart": {
            "type": "bar",
            "data": {"labels": ["a", "b"], "datasets": [{"label": "n", "data": [1, 2.5]}]},
        },
        "alt": "a is 1, b is 2.5",
    },
    "table": {
        "kind": "table",
        "columns": ["in", "out"],
        "rows": [["0", "1"], ["1", "0"]],
        "alt": "a two-row lookup",
        "caption": "Lookup",
    },
    "svg": {"kind": "svg", "file": KEY, "alt": "a plotted curve"},
}


@pytest.mark.parametrize("kind", sorted(GOOD))
def test_every_well_formed_stimulus_passes_its_check(kind: str) -> None:
    assert stimulus_problems(GOOD[kind], kind) == []
    [check] = stimulus_checks(kind, {"stimulus": GOOD[kind]})
    assert check.passed and check.deterministic and check.name == f"stimulus_{kind}_valid"


def test_the_contract_covers_five_stimuli_and_forbids_extra_fields() -> None:
    assert sorted(STIMULUS_MODELS) == ["chart", "code", "diagram", "svg", "table"]
    with pytest.raises(ValidationError):
        parse_stimulus({**GOOD["table"], "answer": "leak"})
    with pytest.raises(ValidationError):
        parse_stimulus({**GOOD["diagram"], "alt": "   "})


BAD: list[tuple[str, dict, str]] = [
    ("diagram", {**GOOD["diagram"], "source": "not a diagram"}, "Mermaid diagram type"),
    ("diagram", {**GOOD["diagram"], "source": "flowchart TD\n click A call x()"}, "click"),
    ("table", {**GOOD["table"], "rows": [["0", "1"], ["1"]]}, "row 1 has 1 cells"),
    ("table", {**GOOD["table"], "columns": ["in", " "]}, "blank"),
    ("table", {**GOOD["table"], "rows": []}, "rows"),
    ("code", {**GOOD["code"], "source": "def f(:\n  pass"}, "does not parse"),
    ("svg", {**GOOD["svg"], "file": "../etc/passwd.svg"}, "not a stored figure key"),
    ("svg", {**GOOD["svg"], "file": "7/" + "A" * 64 + ".svg"}, "not a stored figure key"),
    (
        "chart",
        {
            **GOOD["chart"],
            "chart": {
                "type": "line",
                "data": {"labels": ["a", "b", "c"], "datasets": [{"label": "n", "data": [1, 2]}]},
            },
        },
        "has 2 values but the chart has 3 labels",
    ),
    (
        "chart",
        {
            **GOOD["chart"],
            "chart": {"type": "scatter", "data": {"datasets": [{"label": "n", "data": [1, 2]}]}},
        },
        "needs {x, y} points",
    ),
]


@pytest.mark.parametrize(("kind", "raw", "reason"), BAD)
def test_every_stimulus_check_rejects_malformed_input(kind: str, raw: dict, reason: str) -> None:
    problems = stimulus_problems(raw, kind)
    assert problems, f"{kind} accepted {raw}"
    assert reason in " ".join(problems)
    [check] = stimulus_checks(kind, {"stimulus": raw})
    assert not check.passed and check.evidence


def test_non_python_code_is_not_parsed() -> None:
    pseudo = {"kind": "code", "language": "pseudocode", "source": "for i <- 1 to n do x(i)"}
    assert stimulus_problems(pseudo, "code") == []


def test_kind_must_match_the_blueprint() -> None:
    assert stimulus_problems(None, "table") == ["a table stimulus is required"]
    assert stimulus_problems(GOOD["code"], "none")
    assert stimulus_problems(None, "none") == []
    assert stimulus_problems(GOOD["code"], "table")  # a code stimulus is not a table


def test_flowchart_labels_with_parentheses_are_quoted_on_parse() -> None:
    raw = {**GOOD["diagram"], "source": "flowchart TD\n  A[f(x)] --> B"}
    assert parse_stimulus(raw).source == 'flowchart TD\n  A["f(x)"] --> B'
    assert stimulus_problems(raw, "diagram") == []


def test_stimulus_as_text_covers_all_five_kinds() -> None:
    assert stimulus_as_text(None) == ""
    assert stimulus_as_text(GOOD["code"]) == "Code (python):\nx = 2\nprint(x * 3)"
    diagram = stimulus_as_text(GOOD["diagram"])
    assert "Alt text: A leads to B" in diagram and "A --> B" in diagram
    chart = stimulus_as_text(GOOD["chart"])
    assert "Chart type: bar" in chart and 'Series "n": a = 1, b = 2.5' in chart
    table = stimulus_as_text(GOOD["table"])
    assert table.startswith("Table: Lookup") and "| in | out |" in table and "| 1 | 0 |" in table
    svg = stimulus_as_text(GOOD["svg"])
    assert "Alt text: a plotted curve" in svg and KEY not in svg
    assert stimulus_as_text({"kind": "nope"}).startswith("Stimulus (unreadable)")
    assert stimulus_as_text(GOOD["table"]) == stimulus_as_text(dict(GOOD["table"]))


def test_student_view_is_the_validated_display_fields_only() -> None:
    for kind, raw in GOOD.items():
        view = stimulus_student_view(raw)
        assert view is not None and view["kind"] == kind
        assert set(view) <= set(STIMULUS_MODELS[kind].model_fields)
    assert stimulus_student_view({**GOOD["table"], "rows": [["1"]]}) is None
    assert stimulus_student_view({**GOOD["table"], "expected": "x"}) is None
    assert stimulus_student_view(None) is None


def test_svg_storage_refuses_keys_that_are_not_figure_keys() -> None:
    with pytest.raises(FigureStorageError):
        read_svg("../../secrets.svg")


def test_figures_reexport_the_moved_code() -> None:
    import app.figures.schema as figures
    import app.figures.storage as figure_storage
    import app.stimuli.checks as checks
    import app.stimuli.schema as schema
    import app.stimuli.storage as storage

    assert figures.mermaid_problems is checks.mermaid_problems
    assert figures.ChartSpec is schema.ChartSpec
    assert figures.FIGURE_KEY is schema.FIGURE_KEY
    assert figure_storage.save_svg is storage.save_svg

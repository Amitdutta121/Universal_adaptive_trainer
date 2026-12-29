import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { QuestionBody } from "@/components/question-body";
import type { Stimulus } from "@/lib/api/types";
import { asStimulus, promptStimulus, StimulusRenderer } from "./stimulus-renderer";

vi.mock("mermaid", () => ({
  default: {
    initialize: vi.fn(),
    render: vi.fn(async () => ({ svg: '<svg data-testid="mermaid-svg"></svg>' })),
  },
}));

const charts = vi.hoisted(() => [] as { type: string }[]);
vi.mock("chart.js/auto", () => ({
  default: class {
    constructor(_canvas: unknown, config: { type: string }) {
      charts.push(config);
    }
    destroy() {}
  },
}));

const CODE: Stimulus = { kind: "code", language: "pseudocode", source: "x <- 1\nPRINT x" };
const DIAGRAM: Stimulus = {
  kind: "diagram",
  source: "graph LR\n A-->B",
  alt: "A links to B.",
  caption: "Two hosts.",
};
const CHART = {
  kind: "chart",
  alt: "Hits rise.",
  caption: "",
  chart: { type: "bar", data: { labels: ["a"], datasets: [{ label: "Hits", data: [1] }] } },
} as Stimulus;
const TABLE: Stimulus = {
  kind: "table",
  columns: ["A", "B", "A AND B"],
  rows: [
    ["0", "0", "0"],
    ["1", "1", "1"],
  ],
  alt: "Truth table of AND.",
  caption: "AND",
};
const SVG_FILE = `4/${"b".repeat(64)}.svg`;
const SVG: Stimulus = { kind: "svg", file: SVG_FILE, alt: "A binary tree.", caption: "Tree T." };

describe("StimulusRenderer", () => {
  it("renders code under its language label", () => {
    render(<StimulusRenderer stimulus={CODE} />);
    const code = screen.getByTestId("question-code");
    expect(code).toHaveTextContent("Pseudocode");
    expect(code).toHaveTextContent("PRINT x");
  });

  it("draws a diagram through Mermaid", async () => {
    render(<StimulusRenderer stimulus={DIAGRAM} />);
    expect(screen.getByTestId("diagram-stimulus")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId("mermaid-svg")).toBeInTheDocument());
    expect(screen.getByText("Two hosts.")).toBeInTheDocument();
  });

  it("draws a chart through Chart.js", async () => {
    render(<StimulusRenderer stimulus={CHART} />);
    expect(screen.getByTestId("chart-stimulus")).toBeInTheDocument();
    await waitFor(() => expect(charts.some((chart) => chart.type === "bar")).toBe(true));
  });

  it("renders a table with a header row and its caption", () => {
    render(<StimulusRenderer stimulus={TABLE} />);
    const table = screen.getByRole("table", { name: "Truth table of AND." });
    expect(screen.getAllByRole("columnheader").map((cell) => cell.textContent)).toEqual([
      "A",
      "B",
      "A AND B",
    ]);
    expect(table.querySelectorAll("tbody tr")).toHaveLength(2);
    expect(screen.getByText("AND")).toBeInTheDocument();
  });

  it("shows an SVG through an img, never inline", () => {
    render(<StimulusRenderer stimulus={SVG} />);
    const img = screen.getByRole("img", { name: "A binary tree." });
    expect(img).toHaveAttribute("src", `/api/figures/${SVG_FILE}`);
    expect(document.querySelector("svg")).toBeNull();
  });
});

describe("QuestionBody", () => {
  it("renders the stimulus under the prompt, in place of legacy code", () => {
    render(<QuestionBody prompt="What is A AND B?" stimulus={TABLE} code="print('legacy')" />);
    expect(screen.getByText("What is A AND B?")).toBeInTheDocument();
    expect(screen.getByTestId("table-stimulus")).toBeInTheDocument();
    expect(screen.queryByTestId("question-code")).toBeNull();
  });

  it("still renders a legacy question's code", () => {
    render(<QuestionBody prompt="Predict the output." code="print(1)" />);
    expect(screen.getByTestId("question-code")).toHaveTextContent("print(1)");
  });
});

describe("asStimulus", () => {
  it("accepts the five kinds and rejects anything else", () => {
    for (const stimulus of [CODE, DIAGRAM, CHART, TABLE, SVG]) {
      expect(asStimulus(stimulus)).toBe(stimulus);
    }
    expect(asStimulus(null)).toBeNull();
    expect(asStimulus({ kind: "none" })).toBeNull();
    expect(asStimulus("table")).toBeNull();
  });
});

describe("promptStimulus", () => {
  it("hides a code stimulus that duplicates the code editor's starter code", () => {
    const starter: Stimulus = { kind: "code", language: "python", source: "def f(x):\n    pass" };
    expect(
      promptStimulus({
        response_type: "code_editor",
        stimulus: starter,
        starter_code: starter.source,
      }),
    ).toBeNull();
  });

  it("keeps code stimuli for non-editor responses and non-code stimuli for any response", () => {
    expect(
      promptStimulus({
        response_type: "multiple_choice",
        stimulus: CODE,
        starter_code: CODE.source,
      }),
    ).toBe(CODE);
    expect(
      promptStimulus({
        response_type: "code_editor",
        stimulus: TABLE,
        starter_code: "pass",
      }),
    ).toBe(TABLE);
  });
});

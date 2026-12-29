import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { QuestionDetail } from "@/lib/api/types";
import { QuestionFigureCopies } from "./question-figure-copies";

vi.mock("@/lib/api/queries", () => ({
  useRegenerateFigureCopy: () => ({ mutateAsync: vi.fn(), isPending: false }),
}));

vi.mock("mermaid", () => ({
  default: {
    initialize: vi.fn(),
    render: vi.fn(async () => ({ svg: "<svg></svg>" })),
  },
}));

function copy(ordinal: number, stimulus: Record<string, unknown> | null) {
  return {
    ordinal,
    seed: 100 + ordinal,
    prompt: `Copy ${ordinal} prompt`,
    reference_solution: String(ordinal * 2),
    content: stimulus ? { stimulus } : {},
  };
}

function detail(copies: ReturnType<typeof copy>[]): QuestionDetail {
  return {
    question: { id: 9, blueprint_id: "prog_table_numeric" },
    figure_copies: copies,
    figure_program: "def generate(seed): ...",
  } as unknown as QuestionDetail;
}

const table = (n: number) => ({
  kind: "table",
  columns: ["i", "dp[i]"],
  rows: [[String(n), String(n * n)]],
  alt: `DP table ${n}`,
  caption: "",
});

const SVG_FILE = `9/${"c".repeat(64)}.svg`;

describe("programmatic copy viewer", () => {
  it("renders K table copies side by side, each with its own table and key", () => {
    render(
      <QuestionFigureCopies
        detail={detail([copy(0, table(1)), copy(1, table(2)), copy(2, table(3))])}
      />,
    );
    const section = screen.getByRole("region", { name: "Copies of this question" });
    expect(within(section).getAllByTestId("table-stimulus")).toHaveLength(3);
    expect(screen.getByRole("table", { name: "DP table 2" })).toBeInTheDocument();
    expect(
      screen.getByText("3 copies: each student is shown one, and scored against its key"),
    ).toBeInTheDocument();
    expect(screen.getByText("Program that made the copies")).toBeInTheDocument();
  });

  it("renders diagram, SVG and no-stimulus copies", () => {
    render(
      <QuestionFigureCopies
        detail={detail([
          copy(0, { kind: "diagram", source: "graph LR\n A-->B", alt: "Graph 0", caption: "" }),
          copy(1, { kind: "svg", file: SVG_FILE, alt: "Plot 1", caption: "" }),
          copy(2, null),
        ])}
      />,
    );
    expect(screen.getByTestId("diagram-stimulus")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Plot 1" })).toHaveAttribute(
      "src",
      `/api/figures/${SVG_FILE}`,
    );
    expect(screen.getByText("Copy 2 prompt")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Regenerate" })).toHaveLength(3);
  });

  it("renders nothing for a question without copies", () => {
    const { container } = render(<QuestionFigureCopies detail={detail([])} />);
    expect(container).toBeEmptyDOMElement();
  });
});

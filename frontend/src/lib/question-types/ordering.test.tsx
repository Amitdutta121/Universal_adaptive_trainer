import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ordering } from "./ordering";
import type { StudentQuestion } from "./registry";

function question(allowIndent: boolean): StudentQuestion {
  return {
    attempt_id: 5,
    response_type: "ordering",
    blueprint_id: allowIndent ? "code_parsons" : "text_ordering",
    allow_indent: allowIndent,
    blocks: [
      { id: "s2", text: "Visit neighbours", indent: 0 },
      { id: "s1", text: "Enqueue the start node", indent: 0 },
    ],
  } as unknown as StudentQuestion;
}

describe("ordering", () => {
  it("shows indent controls and a code preview when allow_indent is on", () => {
    const { AnswerInput } = ordering;
    render(<AnswerInput question={question(true)} value={"s1\n    s2"} onChange={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Indent block s1" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Outdent block s2" })).toBeEnabled();
    expect(screen.getByText("Code preview")).toBeInTheDocument();
  });

  it("hides indent controls and drops indents when allow_indent is off", () => {
    const { AnswerInput } = ordering;
    const onChange = vi.fn();
    render(<AnswerInput question={question(false)} value={"s1\n    s2"} onChange={onChange} />);
    expect(screen.queryByRole("button", { name: /Indent block/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Outdent block/ })).toBeNull();
    expect(screen.queryByText("Code preview")).toBeNull();
    expect(screen.getByText("Drag the steps up or down into order.")).toBeInTheDocument();
    // Re-serialised at indent 0: steps carry no nesting.
    expect(onChange).toHaveBeenLastCalledWith("s1\ns2");
  });

  it("reviews steps as a numbered list and code as indented lines", () => {
    const { ReviewContent } = ordering;
    const { unmount } = render(
      <ReviewContent
        content={{
          blocks: [
            { id: "s1", text: "Enqueue the start node" },
            { id: "s2", text: "Visit neighbours" },
          ],
          correct_order: ["s1", "s2"],
        }}
      />,
    );
    expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Enqueue the start node",
      "Visit neighbours",
    ]);
    unmount();

    render(
      <ReviewContent
        content={{
          blocks: [
            { id: "b1", text: "def f():", indent: 0 },
            { id: "b2", text: "return 1", indent: 1 },
          ],
          correct_order: ["b1", "b2"],
        }}
      />,
    );
    expect(screen.queryByRole("listitem")).toBeNull();
    expect(screen.getByText(/def f\(\):\s+return 1/)).toBeInTheDocument();
  });
});

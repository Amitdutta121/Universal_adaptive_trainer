import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { QuestionExplanation } from "./question-explanation";

describe("QuestionExplanation", () => {
  it("renders Markdown lists, inline code and math rather than raw text", () => {
    const { container } = render(
      <QuestionExplanation text={"Correct: `mean()`.\n\n- Option A is wrong\n- Option B, $x^2$"} />,
    );
    expect(container.querySelectorAll("li")).toHaveLength(2);
    expect(container.querySelector("code")?.textContent).toBe("mean()");
    expect(container.querySelector(".katex")).not.toBeNull();
  });

  it("folds a long explanation behind Show more when collapsible", () => {
    render(<QuestionExplanation text={"word ".repeat(80)} collapsible />);
    const toggle = screen.getByRole("button", { name: "Show more" });
    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Show less" })).toBeTruthy();
  });

  it("never folds a short one", () => {
    render(<QuestionExplanation text="Short." collapsible />);
    expect(screen.queryByRole("button")).toBeNull();
  });
});

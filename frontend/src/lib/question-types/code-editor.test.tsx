import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { codeEditor } from "./code-editor";
import type { AnswerInputProps, StudentQuestion } from "./registry";

function served(fields: Record<string, unknown>): StudentQuestion {
  return {
    attempt_id: 21,
    response_type: "code_editor",
    blueprint_id: "code_debugging",
    starter_code: null,
    code_language: "python",
    ...fields,
  } as unknown as StudentQuestion;
}

function Editor({
  question,
  initial = "",
  onRun,
}: {
  question: StudentQuestion;
  initial?: string;
  onRun?: AnswerInputProps["onRun"];
}) {
  const [value, setValue] = useState(initial);
  const { AnswerInput } = codeEditor;
  return <AnswerInput question={question} value={value} onChange={setValue} onRun={onRun} />;
}

// CodeMirror renders one .cm-line per line; join them back into the document.
function editorText() {
  const content = screen.getByLabelText("Your code");
  return Array.from(content.querySelectorAll(".cm-line"))
    .map((line) => line.textContent)
    .join("\n");
}

const STARTER = "def total(xs):\n    return sum(xs) - 1";

describe("code editor", () => {
  it("starts from the starter code and shows the language", () => {
    render(<Editor question={served({ starter_code: STARTER })} />);
    expect(editorText()).toBe(STARTER);
    expect(screen.getByTestId("code-language")).toHaveTextContent("Python");
  });

  it("starts empty without starter code", () => {
    render(<Editor question={served({ blueprint_id: "code_writing" })} />);
    expect(screen.getByLabelText("Your code")).toHaveAttribute("contenteditable", "true");
    expect(screen.getByLabelText("Your code").querySelector(".cm-placeholder")).not.toBeNull();
    expect(screen.queryByRole("button", { name: "Reset to starter code" })).toBeNull();
  });

  it("never overwrites an answer already written, and can reset to the starter", async () => {
    const user = userEvent.setup();
    render(<Editor question={served({ starter_code: STARTER })} initial="def total(xs): ..." />);
    expect(editorText()).toBe("def total(xs): ...");
    await user.click(screen.getByRole("button", { name: "Reset to starter code" }));
    expect(editorText()).toBe(STARTER);
  });

  it("runs the draft with the typed input and shows what it printed", async () => {
    const user = userEvent.setup();
    const onRun = vi.fn().mockResolvedValue({
      stdout: "hi ada\n",
      stderr: "",
      exit_code: 0,
      timed_out: false,
    });
    const code = "name = input()\nprint('hi', name)";
    render(<Editor question={served({})} initial={code} onRun={onRun} />);
    await user.type(screen.getByLabelText("Input"), "ada");
    await user.click(screen.getByRole("button", { name: "Run" }));
    expect(onRun).toHaveBeenCalledWith(code, "ada");
    expect(await screen.findByTestId("run-output")).toHaveTextContent("hi ada");
  });

  it("shows a crash's error and exit code", async () => {
    const user = userEvent.setup();
    const onRun = vi.fn().mockResolvedValue({
      stdout: "",
      stderr: "ZeroDivisionError: division by zero",
      exit_code: 1,
      timed_out: false,
    });
    render(<Editor question={served({})} initial="print(1 / 0)" onRun={onRun} />);
    expect(screen.queryByLabelText("Input")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Run" }));
    const output = await screen.findByTestId("run-output");
    expect(output).toHaveTextContent("ZeroDivisionError");
    expect(output).toHaveTextContent("Exited with code 1");
  });

  it("offers no Run for a non-Python question or a screen that cannot run code", () => {
    const { unmount } = render(
      <Editor question={served({ code_language: "c" })} initial="int x;" onRun={vi.fn()} />,
    );
    expect(screen.queryByRole("button", { name: "Run" })).toBeNull();
    unmount();
    render(<Editor question={served({})} initial="print(1)" />);
    expect(screen.queryByRole("button", { name: "Run" })).toBeNull();
  });
});

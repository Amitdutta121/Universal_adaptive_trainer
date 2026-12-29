import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import { AnswerFieldsKey } from "@/components/question-setup/example-question";
import { multipleChoice } from "./multiple-choice";
import { formatSelection, multipleSelect, parseSelection } from "./multiple-select";
import { questionUI, RESPONSE_UI, responseTypeOf, type StudentQuestion } from "./registry";

const QUESTION = {
  attempt_id: 11,
  question_type: "multiple_choice",
  blueprint_id: "text_multi_select",
  response_type: "multiple_select",
  multi_select: true,
  options: ["TCP", "UDP", "IP", "ARP"],
} as unknown as StudentQuestion;

function Harness({ onValue }: { onValue: (value: string) => void }) {
  const [value, setValue] = useState("");
  const { AnswerInput } = multipleSelect;
  return (
    <AnswerInput
      question={QUESTION}
      value={value}
      onChange={(next) => {
        setValue(next);
        onValue(next);
      }}
    />
  );
}

describe("multiple select", () => {
  it("submits the ticked option indices as '0,2', ascending", async () => {
    const user = userEvent.setup();
    const values: string[] = [];
    render(<Harness onValue={(value) => values.push(value)} />);

    expect(screen.getAllByRole("checkbox")).toHaveLength(4);
    await user.click(screen.getByRole("checkbox", { name: /IP/ }));
    await user.click(screen.getByRole("checkbox", { name: /TCP/ }));
    expect(values.at(-1)).toBe("0,2");

    await user.click(screen.getByRole("checkbox", { name: /IP/ }));
    expect(values.at(-1)).toBe("0");
  });

  it("parses and formats selections the grader's way", () => {
    expect(parseSelection("2, 0 2")).toEqual([0, 2]);
    expect(parseSelection("")).toEqual([]);
    expect(formatSelection([3, 1, 3])).toBe("1,3");
  });

  it("reviews every correct option, the one missed and the wrong pick", () => {
    const { ReviewContent } = multipleSelect;
    render(
      <ReviewContent
        content={{ options: ["TCP", "UDP", "IP", "ARP"], correct_option_indices: [0, 2] }}
        submittedAnswer="0,1"
      />,
    );
    expect(screen.getByText("Correct, selected")).toBeInTheDocument();
    expect(screen.getByText("Correct, missed")).toBeInTheDocument();
    expect(screen.getByText("Your answer")).toBeInTheDocument();
    expect(document.querySelectorAll("[data-correct]")).toHaveLength(2);
  });
});

describe("questionUI", () => {
  it("keys a blueprint question by its response, not its legacy type", () => {
    expect(questionUI(QUESTION)).toBe(multipleSelect);
    // A past-attempt review has the key but not the response type.
    expect(
      questionUI({
        blueprint_id: "text_multi_select",
        question_type: "multiple_choice",
        content: { options: ["a", "b"], correct_option_indices: [1] },
      }),
    ).toBe(multipleSelect);
  });

  it("prefers the API's response_type over the shape of the key", () => {
    // The review page and a past attempt now get `response_type` from the API: a select-all
    // question whose key reads like single choice still gets the select-all review.
    const content = { options: ["a", "b"], correct_option_index: 1 };
    expect(questionUI({ blueprint_id: "text_multi_select", content })).toBe(multipleChoice);
    expect(
      questionUI({ blueprint_id: "text_multi_select", response_type: "multiple_select", content }),
    ).toBe(multipleSelect);
  });

  it("shows a style example's key by the style's response_type when it has one", () => {
    const fields = { options: ["a", "b", "c"], correct_option_indices: [0, 2] };
    render(<AnswerFieldsKey fields={fields} />);
    expect(document.querySelectorAll("[data-correct]")).toHaveLength(2);
    cleanup();
    render(<AnswerFieldsKey fields={{ ...fields, correct_option_index: 0 }} responseType="multiple_choice" />);
    expect(document.querySelectorAll("[data-correct]")).toHaveLength(0);
  });

  it("keeps a legacy question on its question type", () => {
    expect(questionUI({ question_type: "multiple_choice", response_type: "multiple_choice" })).toBe(
      multipleChoice,
    );
  });

  it("covers all eight responses and reads each from its key", () => {
    expect(Object.keys(RESPONSE_UI).sort()).toEqual([
      "code_editor",
      "equation",
      "multiple_choice",
      "multiple_select",
      "numeric",
      "ordering",
      "short_text",
      "true_false",
    ]);
    expect(responseTypeOf({ options: ["a", "b"], correct_option_index: 0 })).toBe(
      "multiple_choice",
    );
    expect(responseTypeOf({ expected: "x", normalizer: "exact" })).toBe("short_text");
    expect(responseTypeOf({ expected: "a*b", variables: ["a", "b"] })).toBe("equation");
    expect(responseTypeOf({ value: 4, calculation: "2*2" })).toBe("numeric");
    expect(responseTypeOf({ correct_answer: false })).toBe("true_false");
    expect(responseTypeOf({ blocks: [], correct_order: [] })).toBe("ordering");
    expect(responseTypeOf({ reference_solution: "x = 1", tests: [] })).toBe("code_editor");
  });
});

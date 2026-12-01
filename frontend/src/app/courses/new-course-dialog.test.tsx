import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { NewCourseDialog } from "./new-course-dialog";

const createCourse = vi.fn();
const assign = vi.fn();

const blueprint = (id: string, label: string, offerable = true) => ({
  id,
  label,
  group: "quick",
  stimulus: "none",
  response: "multiple_choice",
  mode: "direct",
  when_to_use: "",
  verified_by: "",
  offerable,
});

const CATALOG = {
  capabilities: [],
  question_types: [],
  groups: [],
  subjects: [],
  blueprint_groups: [
    {
      id: "quick",
      title: "Quick checks",
      hint: "",
      blueprints: [
        blueprint("text_mcq", "Multiple choice"),
        blueprint("text_tf", "True or false"),
        blueprint("prog_svg_mcq", "Drawn figure (choice)", false),
      ],
    },
  ],
};

vi.mock("@/lib/api/queries", () => ({
  useCreateCourse: () => ({ mutateAsync: createCourse, isPending: false, error: null }),
  useAssessmentCatalog: () => ({ data: CATALOG }),
}));

describe("NewCourseDialog", () => {
  beforeEach(() => {
    createCourse.mockReset();
    createCourse.mockResolvedValue({ id: 9 });
    assign.mockReset();
    vi.stubGlobal("location", { ...window.location, assign });
  });

  it("asks only for a name, not a subject", () => {
    render(<NewCourseDialog onOpenChange={() => {}} />);
    expect(screen.getByRole("button", { name: "Create course" })).toBeDisabled();
    expect(screen.queryByText("Subject")).not.toBeInTheDocument();
  });

  it("creates the course and lands on its assistant page", async () => {
    const user = userEvent.setup();
    render(<NewCourseDialog onOpenChange={() => {}} />);

    await user.type(screen.getByLabelText("Course name"), "CS 135");
    await user.click(screen.getByRole("button", { name: "Create course" }));

    // No subject assumed: the assistant sets it once it knows what is taught.
    expect(createCourse).toHaveBeenCalledWith({
      name: "CS 135",
      description: null,
      subject: "custom",
    });
    expect(assign).toHaveBeenCalledWith("/courses/9/assistant");
  });

  it("sends the blueprints only once the professor changes them", async () => {
    const user = userEvent.setup();
    render(<NewCourseDialog onOpenChange={() => {}} />);

    await user.type(screen.getByLabelText("Course name"), "CS 202");
    await user.click(screen.getByRole("button", { name: /Question blueprints/ }));
    expect(screen.getByLabelText(/True or false/)).toBeChecked();
    expect(screen.getByLabelText(/Drawn figure/)).toBeDisabled();
    await user.click(screen.getByLabelText(/True or false/));
    await user.click(screen.getByRole("button", { name: "Create course" }));

    expect(createCourse).toHaveBeenCalledWith({
      name: "CS 202",
      description: null,
      subject: "custom",
      allowed_blueprints: ["text_mcq"],
    });
  });
});

import { describe, expect, it } from "vitest";
import { NOTEBOOK_QUESTIONS } from "./mock-notebooks";
import {
  buildStudentNotebook,
  gradeSubmission,
  NotebookReadError,
  parseNotebook,
  type SampleId,
  sampleNotebook,
  taskCells,
} from "./notebook-model";

const flat = (nb: ReturnType<typeof buildStudentNotebook>) =>
  nb.cells.map((c) => c.source.join("")).join("\n");

describe("student notebook", () => {
  it.each(NOTEBOOK_QUESTIONS)("$id leaks no reference or hidden test", (q) => {
    const text = flat(buildStudentNotebook(q));
    for (const cell of q.cells) {
      if (cell.role === "hidden_test") expect(text).not.toContain(cell.source);
      if (cell.role === "task" && cell.reference !== cell.source)
        expect(text).not.toContain(cell.reference);
    }
  });

  it("is valid nbformat 4 JSON that round-trips", () => {
    const nb = buildStudentNotebook(NOTEBOOK_QUESTIONS[0]);
    const back = parseNotebook(JSON.stringify(nb));
    expect(back.nbformat).toBe(4);
    expect(back.cells.every((c) => Array.isArray(c.source))).toBe(true);
  });

  it("rejects a non-notebook file", () => {
    expect(() => parseNotebook("not json")).toThrow(NotebookReadError);
    expect(() => parseNotebook('{"a": 1}')).toThrow(NotebookReadError);
  });
});

describe("grading samples", () => {
  it.each(NOTEBOOK_QUESTIONS)("$id grades every sample", (q) => {
    const n = taskCells(q).length;
    const grade = (id: SampleId) => gradeSubmission(q, sampleNotebook(q, id));

    expect(grade("correct").score).toBe(1);
    expect(grade("untouched").outcomes.every((o) => o.status === "not_attempted")).toBe(true);
    expect(grade("one_wrong").outcomes.at(-1)?.status).toBe("failed");
    expect(grade("one_wrong").score).toBeCloseTo((n - 1) / n);

    const colab = grade("colab_lines");
    expect(colab.score).toBe(1);
    expect(colab.stripped).toEqual([
      "!pip install -q pandas numpy",
      "%matplotlib inline",
      "from google.colab import files",
    ]);

    const markerLost = grade("marker_lost");
    expect(markerLost.outcomes[0]).toMatchObject({ match: "metadata", status: "passed" });

    expect(grade("cell_lost").outcomes[0].status).toBe("not_found");
  });
});

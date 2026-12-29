/**
 * Pure logic for the notebook question prototype: build the student `.ipynb`, read a submitted
 * one back, and grade it. Building and extraction are real (nbformat 4 JSON, marker + metadata
 * matching, Colab-only line stripping). Grading is mocked: nothing runs Python here.
 * TODO(real): extraction and grading move to the backend, which re-runs the code in the executor.
 */

import { marker, type NotebookQuestion, type TaskCell } from "./mock-notebooks";

const META_KEY = "adaptive_trainer";

interface IpynbCell {
  cell_type: "markdown" | "code";
  metadata: Record<string, unknown>;
  source: string[];
  outputs?: unknown[];
  execution_count?: number | null;
}

export interface Ipynb {
  cells: IpynbCell[];
  metadata: Record<string, unknown>;
  nbformat: number;
  nbformat_minor: number;
}

function toLines(text: string): string[] {
  const lines = text.split("\n");
  return lines.map((line, i) => (i < lines.length - 1 ? `${line}\n` : line));
}

function codeCell(source: string, metadata: Record<string, unknown> = {}): IpynbCell {
  return {
    cell_type: "code",
    metadata,
    source: toLines(source),
    outputs: [],
    execution_count: null,
  };
}

function markdownCell(source: string): IpynbCell {
  return { cell_type: "markdown", metadata: {}, source: toLines(source) };
}

export const taskCells = (q: NotebookQuestion): TaskCell[] =>
  q.cells.filter((c): c is TaskCell => c.role === "task");

/** The notebook a student downloads: no references, no hidden tests. */
export function buildStudentNotebook(
  q: NotebookQuestion,
  fill: (cell: TaskCell) => string = (cell) => cell.source,
): Ipynb {
  const cells: IpynbCell[] = [];
  for (const cell of q.cells) {
    if (cell.role === "hidden_test") continue;
    if (cell.role === "instructions") cells.push(markdownCell(cell.source));
    else if (cell.role === "task")
      cells.push(codeCell(fill(cell), { [META_KEY]: { question: q.id, task: cell.taskId } }));
    else cells.push(codeCell(cell.source, { [META_KEY]: { question: q.id, role: cell.role } }));
  }
  cells.push(
    markdownCell(
      "---\n**Submit:** File → Download → Download .ipynb, then upload the file on the question page.",
    ),
  );
  return {
    cells,
    metadata: {
      kernelspec: { name: "python3", display_name: "Python 3", language: "python" },
      language_info: { name: "python" },
      colab: { provenance: [] },
      [META_KEY]: { question: q.id },
    },
    nbformat: 4,
    nbformat_minor: 4,
  };
}

export function notebookFileName(q: NotebookQuestion): string {
  return `${q.id}.ipynb`;
}

// --- Reading a submission back ---------------------------------------------------------------

export type TaskMatch = "marker" | "metadata" | "missing";

export type TaskStatus = "passed" | "failed" | "not_attempted" | "not_found";

export interface TaskOutcome {
  taskId: string;
  match: TaskMatch;
  status: TaskStatus;
  failure?: { test: string; message: string };
  /** Grading of edited code that is not one of the mock attempts is guessed, not run. */
  guessed?: boolean;
}

export interface Submission {
  outcomes: TaskOutcome[];
  stripped: string[];
  score: number;
}

export class NotebookReadError extends Error {}

const sourceOf = (cell: { source?: unknown }): string =>
  Array.isArray(cell.source) ? cell.source.join("") : String(cell.source ?? "");

const normalize = (code: string) =>
  code
    .split("\n")
    .map((line) => line.trimEnd())
    .filter((line) => line.length > 0)
    .join("\n");

/** Lines that only work in Colab or Jupyter; dropped before the code is run. */
export function isColabOnly(line: string): boolean {
  const trimmed = line.trim();
  return trimmed.startsWith("!") || trimmed.startsWith("%") || trimmed.includes("google.colab");
}

export function parseNotebook(text: string): Ipynb {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    throw new NotebookReadError("This file is not a notebook (.ipynb).");
  }
  if (!data || typeof data !== "object" || !Array.isArray((data as Ipynb).cells)) {
    throw new NotebookReadError("This file is not a notebook (.ipynb).");
  }
  return data as Ipynb;
}

function findTaskCell(nb: Ipynb, n: number, taskId: string): { code: string; match: TaskMatch } {
  const code = nb.cells.filter((c) => c.cell_type === "code");
  const byMarker = code.find((c) => sourceOf(c).includes(marker(n)));
  if (byMarker) return { code: sourceOf(byMarker), match: "marker" };
  const byMeta = code.find((c) => {
    const meta = c.metadata?.[META_KEY] as { task?: string } | undefined;
    return meta?.task === taskId;
  });
  if (byMeta) return { code: sourceOf(byMeta), match: "metadata" };
  return { code: "", match: "missing" };
}

/** Mock grading. TODO(real): run setup + given + student task cells + hidden tests server-side. */
export function gradeSubmission(q: NotebookQuestion, nb: Ipynb): Submission {
  const stripped = nb.cells
    .filter((c) => c.cell_type === "code")
    .flatMap((c) => sourceOf(c).split("\n"))
    .filter(isColabOnly)
    .map((line) => line.trim());

  const outcomes = taskCells(q).map((cell, i): TaskOutcome => {
    const found = findTaskCell(nb, i + 1, cell.taskId);
    if (found.match === "missing") {
      return { taskId: cell.taskId, match: "missing", status: "not_found" };
    }
    const code = normalize(
      found.code
        .split("\n")
        .filter((line) => !isColabOnly(line))
        .join("\n"),
    );
    const base = { taskId: cell.taskId, match: found.match };
    if (code === normalize(cell.source)) return { ...base, status: "not_attempted" };
    if (code === normalize(cell.reference)) return { ...base, status: "passed" };
    if (code === normalize(cell.wrong))
      return { ...base, status: "failed", failure: cell.wrongFailure };
    return { ...base, status: "passed", guessed: true };
  });

  const passed = outcomes.filter((o) => o.status === "passed").length;
  return { outcomes, stripped, score: passed / outcomes.length };
}

// --- Sample submissions, so the result states can be reviewed without Colab ---------------------

export type SampleId = "correct" | "one_wrong" | "untouched" | "colab_lines" | "marker_lost" | "cell_lost";

export const SAMPLES: { id: SampleId; label: string }[] = [
  { id: "correct", label: "All correct" },
  { id: "one_wrong", label: "Last task wrong" },
  { id: "untouched", label: "Not started" },
  { id: "colab_lines", label: "With Colab-only lines" },
  { id: "marker_lost", label: "Marker line deleted" },
  { id: "cell_lost", label: "Task cell deleted" },
];

export function sampleNotebook(q: NotebookQuestion, sample: SampleId): Ipynb {
  const tasks = taskCells(q);
  const last = tasks[tasks.length - 1];
  const first = tasks[0];
  const withoutMarker = (code: string) =>
    code
      .split("\n")
      .filter((line) => !line.startsWith("# TASK"))
      .join("\n");

  switch (sample) {
    case "correct":
      return buildStudentNotebook(q, (c) => c.reference);
    case "one_wrong":
      return buildStudentNotebook(q, (c) => (c === last ? c.wrong : c.reference));
    case "untouched":
      return buildStudentNotebook(q);
    case "colab_lines": {
      const nb = buildStudentNotebook(q, (c) => c.reference);
      nb.cells.unshift(
        codeCell("!pip install -q pandas numpy\n%matplotlib inline\nfrom google.colab import files"),
      );
      return nb;
    }
    case "marker_lost":
      return buildStudentNotebook(q, (c) => (c === first ? withoutMarker(c.reference) : c.reference));
    case "cell_lost": {
      const nb = buildStudentNotebook(q, (c) => c.reference);
      nb.cells = nb.cells.filter((c) => {
        const meta = c.metadata?.[META_KEY] as { task?: string } | undefined;
        return meta?.task !== first.taskId;
      });
      return nb;
    }
  }
}

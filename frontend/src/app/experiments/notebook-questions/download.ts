import type { NotebookQuestion } from "./mock-notebooks";
import { buildStudentNotebook, notebookFileName } from "./notebook-model";

export function downloadStudentNotebook(q: NotebookQuestion) {
  const json = JSON.stringify(buildStudentNotebook(q), null, 1);
  const url = URL.createObjectURL(new Blob([json], { type: "application/x-ipynb+json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = notebookFileName(q);
  link.click();
  URL.revokeObjectURL(url);
}

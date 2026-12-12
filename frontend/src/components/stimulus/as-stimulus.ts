import type { Stimulus } from "@/lib/api/types";

/**
 * A stored `content.stimulus`, when it is one the renderer knows; `null` otherwise.
 * Kept out of the "use client" renderer so server components can call it.
 */
export function asStimulus(value: unknown): Stimulus | null {
  if (!value || typeof value !== "object") return null;
  const kind = (value as { kind?: unknown }).kind;
  return kind === "code" ||
    kind === "diagram" ||
    kind === "chart" ||
    kind === "table" ||
    kind === "svg"
    ? (value as Stimulus)
    : null;
}

/**
 * The stimulus to show in the prompt card while the student is answering.
 *
 * For `code_completion` and `code_debugging`, the code stimulus is already pre-filled into the
 * code editor (which also offers "Reset to starter code"), so repeating the exact same code
 * block beside the editor is redundant. Once answered (or on review screens without the editor),
 * render `question.stimulus` directly.
 */
export function promptStimulus(question: {
  response_type?: string | null;
  stimulus?: Stimulus | null;
  starter_code?: string | null;
}): Stimulus | null {
  const stimulus = question.stimulus ?? null;
  if (
    question.response_type === "code_editor" &&
    stimulus?.kind === "code" &&
    question.starter_code != null &&
    stimulus.source === question.starter_code
  ) {
    return null;
  }
  return stimulus;
}

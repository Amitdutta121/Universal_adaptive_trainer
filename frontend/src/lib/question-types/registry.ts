/**
 * Every per-question-type UI piece, behind one lookup.
 *
 * A screen never branches on a `question_type` string: it reads the type's entry here and
 * renders what the entry hands it. Adding a type means adding one file next to this one and
 * one line in `QUESTION_TYPE_UI`. An entry of `null` is a type the backend knows about whose
 * UI is not built yet; screens treat it like an unknown type.
 */

import type React from "react";
import type {
  QuestionDetail,
  QuestionKind,
  QuestionType,
  ResponseType,
  ServedQuestionOut,
} from "@/lib/api/types";
import { codeCompletion } from "./code-completion";
import { codeEditor } from "./code-editor";
import { coding } from "./coding";
import { debugging } from "./debugging";
import { equationResponse } from "./equation-response";
import { multipleChoice } from "./multiple-choice";
import { multipleSelect } from "./multiple-select";
import { numericResponse } from "./numeric-response";
import { ordering, parsons } from "./ordering";
import { outputPrediction } from "./output-prediction";
import { shortText } from "./short-text";
import { trueFalse } from "./true-false";

/** The question as the student is served it: no answer key. */
export type StudentQuestion = ServedQuestionOut;

/** The stored `content` dict, answer key included. */
export type QuestionContent = NonNullable<QuestionDetail["content"]>;

/**
 * Every type id the registry is keyed by. `numeric_response` and `equation_response` are
 * listed explicitly because the backend adds them (T0a) before `schema.d.ts` is regenerated;
 * once it is, they are already members of `QuestionType` and this union collapses into it.
 */
export type RegistryQuestionType = QuestionType | "numeric_response" | "equation_response";

export type AnswerInputProps = {
  question: StudentQuestion;
  value: string;
  onChange(v: string): void;
  /** Free-text inputs submit on Ctrl/Cmd+Enter; the others ignore it. */
  onSubmit?(): void;
  /** Python code questions: run the draft and return its output, without submitting. */
  onRun?(code: string, stdin: string): Promise<RunCodeResult>;
};

export type RunCodeResult = {
  stdout: string;
  stderr: string;
  exit_code: number | null;
  timed_out: boolean;
  truncated?: boolean;
};

export type ReviewContentProps = {
  content: QuestionContent;
  /** What the student submitted, when the screen still knows it (not for past attempts). */
  submittedAnswer?: string;
};

/** The instructor review page's per-type body: answer key, checks, and inline editing. */
export type AuthoringReviewProps = {
  detail: QuestionDetail;
  isInlineEditing: boolean;
  promptEdit: string;
  referenceEdit: string;
  testsEdit: string;
  onPromptEdit: (value: string) => void;
  onReferenceEdit: (value: string) => void;
  onTestsEdit: (value: string) => void;
};

export type QuestionTypeUI = {
  /** Full display name ("Multiple choice"). */
  label: string;
  /** Short display name for tight rows ("MCQ"). */
  shortLabel: string;
  answerLabel: string;
  AnswerInput: React.FC<AnswerInputProps>;
  /** What was correct, shown to the student once the question is answered. */
  ReviewContent: React.FC<ReviewContentProps>;
  /**
   * Whether the student review also shows the stored reference solution and tests. Only the
   * executable types carry information there that `ReviewContent` does not already show.
   */
  showReferenceSolution?: boolean;
  /**
   * Whether the student is given `content.code` to read with the prompt. Mirrors the backend
   * type's `shows_code`; the review page shows the same snippet under the question.
   */
  showsCode?: boolean;
  /** Shown next to the type in the generate controls (kept as it was displayed before T0b). */
  kind: QuestionKind;
  /** Has distractor options, so "poor distractors" is a reason a reviewer may give. */
  hasDistractors?: boolean;
  /** Has executable tests, so test-related rejection reasons apply. */
  hasTests?: boolean;
  AuthoringReview: React.FC<AuthoringReviewProps>;
};

/** Insertion order is the canonical order every type picker and filter uses. */
export const QUESTION_TYPE_UI: Record<RegistryQuestionType, QuestionTypeUI | null> = {
  multiple_choice: multipleChoice,
  true_false: trueFalse,
  output_prediction: outputPrediction,
  code_completion: codeCompletion,
  debugging: debugging,
  parsons: parsons,
  coding: coding,
  numeric_response: numericResponse,
  equation_response: equationResponse,
};

/** The registry entry for a type, or null when the type is absent, unknown or not built. */
export function questionTypeUI(
  questionType: RegistryQuestionType | null | undefined,
): QuestionTypeUI | null {
  return questionType ? (QUESTION_TYPE_UI[questionType] ?? null) : null;
}

/** The types with a built UI, in canonical order. */
export const BUILT_QUESTION_TYPES: readonly QuestionType[] = (
  Object.keys(QUESTION_TYPE_UI) as RegistryQuestionType[]
).filter((type): type is QuestionType => QUESTION_TYPE_UI[type] !== null);

/** Display name for any type; an unbuilt one falls back to its id with spaces. A blueprint
 * style or quiz question (ADR-086) may carry no legacy type in the API's types. */
export function questionTypeLabel(questionType: RegistryQuestionType | null | undefined): string {
  if (!questionType) return "Question";
  return QUESTION_TYPE_UI[questionType]?.label ?? questionType.replace(/_/g, " ");
}

/** Short display name for any type; an unbuilt one falls back to its id with spaces. */
export function questionTypeShortLabel(questionType: RegistryQuestionType): string {
  return QUESTION_TYPE_UI[questionType]?.shortLabel ?? questionType.replace(/_/g, " ");
}

/**
 * The widget for every response a blueprint question (ADR-086) is answered with, keyed by
 * `response_type`. A blueprint question is always shown through this map; a question written
 * before blueprints keeps its legacy type's entry in `QUESTION_TYPE_UI` (its own reviewer
 * panels and labels), so existing courses render exactly as before.
 */
export const RESPONSE_UI: Record<ResponseType, QuestionTypeUI> = {
  multiple_choice: multipleChoice,
  multiple_select: multipleSelect,
  true_false: trueFalse,
  short_text: shortText,
  numeric: numericResponse,
  equation: equationResponse,
  ordering: ordering,
  code_editor: codeEditor,
};

/**
 * The response a stored blueprint answer key is for, read from its fields (the frozen
 * response contracts in `app/responses/`). A fallback only: the API sends `response_type` on
 * questions and styles; this covers a payload without it (a row from an unregistered blueprint,
 * an assistant draft from before the field existed).
 */
export function responseTypeOf(content: Record<string, unknown> | null | undefined): ResponseType | null {
  if (!content) return null;
  if (Array.isArray(content.correct_option_indices)) return "multiple_select";
  if (typeof content.correct_option_index === "number") return "multiple_choice";
  if (typeof content.correct_answer === "boolean") return "true_false";
  if (Array.isArray(content.correct_order)) return "ordering";
  if (Array.isArray(content.variables)) return "equation";
  if (typeof content.value === "number") return "numeric";
  if ("reference_solution" in content || Array.isArray(content.tests)) return "code_editor";
  if (typeof content.expected === "string") return "short_text";
  return null;
}

/** What a screen knows about a question when it picks the question's UI. */
export type QuestionUIKey = {
  blueprint_id?: string | null;
  response_type?: ResponseType | null;
  question_type?: RegistryQuestionType | null;
  /** The stored answer key: its shape is the fallback when the API sent no `response_type`. */
  content?: Record<string, unknown> | null;
};

/**
 * The UI for one question. A blueprint question goes by its response (served `response_type`,
 * or the shape of its key); a legacy question by its `question_type`, falling back to the
 * response the server says it is answered with.
 */
export function questionUI(key: QuestionUIKey): QuestionTypeUI | null {
  if (key.blueprint_id) {
    const response = key.response_type ?? responseTypeOf(key.content);
    if (response) return RESPONSE_UI[response];
  }
  return (
    questionTypeUI(key.question_type) ?? (key.response_type ? RESPONSE_UI[key.response_type] : null)
  );
}

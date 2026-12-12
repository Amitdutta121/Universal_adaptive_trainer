"use client";

import { CodeEditorAnswerInput, CodeEditorAuthoringReview } from "./code-editor";
import type { QuestionTypeUI } from "./registry";
import { CODE_ANSWER_LABEL, NoReviewContent } from "./text-answer";

export const coding: QuestionTypeUI = {
  kind: "testable_program",
  hasTests: true,
  label: "Coding",
  shortLabel: "Coding",
  answerLabel: CODE_ANSWER_LABEL,
  AnswerInput: CodeEditorAnswerInput,
  ReviewContent: NoReviewContent,
  showReferenceSolution: true,
  AuthoringReview: CodeEditorAuthoringReview,
};

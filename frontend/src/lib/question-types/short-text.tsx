"use client";

import type { AnswerInputProps, QuestionTypeUI, ReviewContentProps } from "./registry";
import { NoReviewerExtras } from "./review-panels";
import { TextAnswerInput } from "./text-answer";

const ANSWER_LABEL = "Your answer";

/** A typed answer, a word or a few lines (a printed output, a hex value, a term). */
export function ShortTextAnswerInput(props: AnswerInputProps) {
  return (
    <TextAnswerInput
      {...props}
      label={ANSWER_LABEL}
      rows={4}
      placeholder={props.question.answer_hint ?? "Type your answer"}
    />
  );
}

function Labelled({ label, text }: { label: string; text: string }) {
  return (
    <div className="space-y-1">
      <div className="font-medium text-[11px] text-muted-foreground uppercase tracking-[0.14em]">
        {label}
      </div>
      <pre className="overflow-x-auto whitespace-pre-wrap rounded-lg border border-border/70 bg-muted/20 p-3 font-mono text-foreground text-xs leading-6">
        {text}
      </pre>
    </div>
  );
}

/**
 * The expected answer beside what the student typed. Reads `expected` (a short-text response,
 * ADR-086) or `expected_output` (a legacy output-prediction question).
 */
export function ExpectedAnswerReview({
  content,
  submittedAnswer,
  expectedLabel = "Expected answer",
  submittedLabel = "Your answer",
}: ReviewContentProps & { expectedLabel?: string; submittedLabel?: string }) {
  const expected =
    typeof content.expected === "string"
      ? content.expected
      : typeof content.expected_output === "string"
        ? content.expected_output
        : null;
  if (expected === null) return null;
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Labelled label={expectedLabel} text={expected} />
      {submittedAnswer !== undefined ? (
        <Labelled
          label={submittedLabel}
          text={submittedAnswer.trim() === "" ? "(nothing submitted)" : submittedAnswer}
        />
      ) : null}
    </div>
  );
}

export const shortText: QuestionTypeUI = {
  kind: "discrete",
  label: "Short answer",
  shortLabel: "Short",
  answerLabel: ANSWER_LABEL,
  AnswerInput: ShortTextAnswerInput,
  ReviewContent: ExpectedAnswerReview,
  AuthoringReview: NoReviewerExtras,
};

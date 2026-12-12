"use client";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type {
  AnswerInputProps,
  QuestionTypeUI,
  ReviewContentProps,
} from "./registry";
import { NoReviewerExtras } from "./review-panels";

const ANSWER_LABEL = "True or false";

function TrueFalseAnswerInput({ question, value: answer, onChange }: AnswerInputProps) {
  return (
    <fieldset className="space-y-3">
      <legend className="font-medium text-foreground text-sm">{ANSWER_LABEL}</legend>
      {[
        ["true", "True"],
        ["false", "False"],
      ].map(([value, label]) => (
        <label
          key={value}
          className={cn(
            "flex cursor-pointer items-center gap-3 rounded-[1.15rem] border p-4 transition-all duration-200",
            answer === value
              ? "border-primary/45 bg-primary/8 shadow-[0_16px_34px_-28px_rgb(20_91_84_/_0.55)]"
              : "border-border/70 bg-card/75 hover:border-primary/30 hover:bg-white/90",
          )}
        >
          <input
            type="radio"
            name={`question-${question.attempt_id}`}
            value={value}
            checked={answer === value}
            onChange={(event) => onChange(event.target.value)}
            className="accent-[var(--accent-solid)]"
          />
          <span className="font-medium text-foreground text-sm">{label}</span>
        </label>
      ))}
    </fieldset>
  );
}

// Correct true/false answer, plus the student's answer only when it was
// actually wrong (matching correct answers add nothing worth reading).
function TrueFalseReview({ content, submittedAnswer }: ReviewContentProps) {
  const correct = content.correct_answer;
  if (typeof correct !== "boolean") return null;
  const correctLabel = correct ? "True" : "False";
  const submittedNormalized = submittedAnswer?.trim().toLowerCase();
  const submittedLabel =
    submittedNormalized === "true" ? "True" : submittedNormalized === "false" ? "False" : null;

  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <Badge variant="secondary">Correct answer: {correctLabel}</Badge>
      {submittedLabel && submittedLabel !== correctLabel ? (
        <Badge variant="destructive">Your answer: {submittedLabel}</Badge>
      ) : null}
    </div>
  );
}

export const trueFalse: QuestionTypeUI = {
  kind: "discrete",
  label: "True / false",
  shortLabel: "T/F",
  answerLabel: ANSWER_LABEL,
  AnswerInput: TrueFalseAnswerInput,
  ReviewContent: TrueFalseReview,
  AuthoringReview: NoReviewerExtras,
};

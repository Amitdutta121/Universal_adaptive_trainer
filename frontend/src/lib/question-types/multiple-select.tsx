"use client";

import { CheckCircle2, XCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import { OptionText } from "./multiple-choice";
import type { AnswerInputProps, QuestionTypeUI, ReviewContentProps } from "./registry";
import { NoReviewerExtras } from "./review-panels";

const ANSWER_LABEL = "Select every correct answer";

/** The chosen option indices of an answer (`"0,2"`, `"0 2"`), sorted and deduplicated. */
export function parseSelection(answer: string | undefined): number[] {
  if (!answer) return [];
  const picked = answer
    .split(/[\s,]+/)
    .filter(Boolean)
    .map((part) => Number.parseInt(part, 10))
    .filter((index) => Number.isInteger(index) && index >= 0);
  return [...new Set(picked)].sort((a, b) => a - b);
}

/** The answer the grader reads: the chosen indices, ascending, comma-separated (`"0,2"`). */
export function formatSelection(indices: Iterable<number>): string {
  return [...new Set(indices)].sort((a, b) => a - b).join(",");
}

// Checkboxes, lettered A, B, C... like the single-choice radios.
function MultipleSelectAnswerInput({ question, value, onChange }: AnswerInputProps) {
  const options = question.options ?? [];
  const selected = new Set(parseSelection(value));
  const toggle = (index: number, on: boolean) => {
    const next = new Set(selected);
    if (on) next.add(index);
    else next.delete(index);
    onChange(formatSelection(next));
  };
  return (
    <fieldset className="space-y-3">
      <legend className="font-medium text-foreground text-sm">{ANSWER_LABEL}</legend>
      {options.map((option, index) => {
        const checked = selected.has(index);
        return (
          <label
            key={`${question.attempt_id}-${option}`}
            className={cn(
              "group flex cursor-pointer items-start gap-3 rounded-[1.15rem] border p-4 transition-all duration-200",
              checked
                ? "border-primary/45 bg-primary/8 shadow-[0_16px_34px_-28px_rgb(20_91_84_/_0.55)]"
                : "border-border/70 bg-card/75 hover:border-primary/30 hover:bg-white/90",
            )}
          >
            <input
              type="checkbox"
              name={`question-${question.attempt_id}`}
              value={index}
              checked={checked}
              onChange={(event) => toggle(index, event.target.checked)}
              className="mt-1 accent-[var(--accent-solid)]"
            />
            <div className="flex min-w-0 flex-1 items-start justify-between gap-3">
              <OptionText option={option} className="text-foreground text-sm leading-7" />
              <span
                className={cn(
                  "rounded-full px-2 py-1 font-mono text-[10px] uppercase tracking-[0.18em] transition-colors",
                  checked
                    ? "bg-primary text-primary-foreground"
                    : "bg-muted text-muted-foreground group-hover:bg-accent group-hover:text-accent-foreground",
                )}
              >
                {String.fromCharCode(65 + index)}
              </span>
            </div>
          </label>
        );
      })}
    </fieldset>
  );
}

// Every option: each correct one marked, and each the student got wrong (ticked but not
// correct, or correct but left unticked) marked against their answer.
function MultipleSelectReview({ content, submittedAnswer }: ReviewContentProps) {
  const options = Array.isArray(content.options)
    ? (content.options as unknown[]).filter(
        (option): option is string => typeof option === "string",
      )
    : [];
  const correct = Array.isArray(content.correct_option_indices)
    ? new Set(
        (content.correct_option_indices as unknown[]).filter(
          (index): index is number => typeof index === "number",
        ),
      )
    : null;
  if (options.length === 0 || !correct || correct.size === 0) return null;
  const chosen = submittedAnswer === undefined ? null : new Set(parseSelection(submittedAnswer));

  return (
    <div className="space-y-2">
      {options.map((option, index) => {
        const isCorrect = correct.has(index);
        const picked = chosen?.has(index) ?? false;
        const pickedWrong = picked && !isCorrect;
        const missed = chosen !== null && isCorrect && !picked;
        return (
          <div
            key={option}
            data-correct={isCorrect || undefined}
            className={cn(
              "flex items-start justify-between gap-3 rounded-[0.9rem] border px-3 py-2 text-sm",
              isCorrect
                ? "border-emerald-500/35 bg-emerald-50 text-emerald-900"
                : pickedWrong
                  ? "border-rose-500/30 bg-rose-50 text-rose-900"
                  : "border-border/60 bg-muted/10 text-foreground",
            )}
          >
            <span className="flex min-w-0 items-start gap-1.5">
              <span>{String.fromCharCode(65 + index)}.</span>
              <OptionText option={option} />
            </span>
            <span className="flex shrink-0 items-center gap-1 font-medium text-xs">
              {isCorrect ? (
                <>
                  <CheckCircle2 className="size-3.5" />
                  {picked ? "Correct, selected" : missed ? "Correct, missed" : "Correct"}
                </>
              ) : null}
              {pickedWrong ? (
                <>
                  <XCircle className="size-3.5" /> Your answer
                </>
              ) : null}
            </span>
          </div>
        );
      })}
    </div>
  );
}

export const multipleSelect: QuestionTypeUI = {
  kind: "discrete",
  hasDistractors: true,
  label: "Select all",
  shortLabel: "Select all",
  answerLabel: ANSWER_LABEL,
  AnswerInput: MultipleSelectAnswerInput,
  ReviewContent: MultipleSelectReview,
  AuthoringReview: NoReviewerExtras,
};

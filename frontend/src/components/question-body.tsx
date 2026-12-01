import { PromptText } from "@/components/prompt-text";
import { QuestionCode } from "@/components/question-code";
import { QuestionFigure } from "@/components/question-figure";
import { StimulusRenderer } from "@/components/stimulus/stimulus-renderer";
import type { QuestionFigure as Figure, Stimulus } from "@/lib/api/types";
import { cn } from "@/lib/utils";

/**
 * A question as it is read: the prompt, then what the student reads beside it.
 *
 * A blueprint question (ADR-086) carries a `stimulus`; a question written before blueprints may
 * instead carry a `figure` (ADR-080) or a `code` listing, which still render here.
 */
export function QuestionBody({
  prompt,
  stimulus,
  figure,
  code,
  className,
  promptClassName,
}: {
  prompt: string;
  stimulus?: Stimulus | null;
  /** Legacy questions only. */
  figure?: Figure | null;
  /** Legacy questions only: output prediction, code completion and debugging code. */
  code?: string | null;
  className?: string;
  promptClassName?: string;
}) {
  return (
    <div className={cn("space-y-4", className)}>
      <PromptText text={prompt} className={promptClassName} />
      {stimulus ? <StimulusRenderer stimulus={stimulus} /> : null}
      {!stimulus && figure ? <QuestionFigure figure={figure} /> : null}
      {!stimulus && code ? <QuestionCode code={code} /> : null}
    </div>
  );
}

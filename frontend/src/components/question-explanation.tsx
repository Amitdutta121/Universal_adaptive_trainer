"use client";

import { useState } from "react";
import { PromptText } from "@/components/prompt-text";
import { cn } from "@/lib/utils";

/** Past this many characters a collapsible explanation opens folded. */
const FOLD_CHARS = 240;

/**
 * A question's explanation, rendered like its prompt (Markdown lists, inline code, `$…$`
 * math). One component for the student's feedback and the instructor review page.
 * `collapsible` folds a long one to a few lines behind "Show more".
 */
export function QuestionExplanation({
  text,
  collapsible = false,
  className,
}: {
  text: string;
  collapsible?: boolean;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const folded = collapsible && !open && text.length > FOLD_CHARS;
  return (
    <div className={className}>
      <PromptText
        text={text}
        className={cn(
          "space-y-2 text-[13.5px] leading-6",
          folded &&
            "max-h-[4.5rem] overflow-hidden [mask-image:linear-gradient(to_bottom,black_55%,transparent)]",
        )}
      />
      {collapsible && text.length > FOLD_CHARS ? (
        <button
          type="button"
          aria-expanded={open}
          className="mt-1 text-primary text-xs underline-offset-2 hover:underline"
          onClick={() => setOpen((value) => !value)}
        >
          {open ? "Show less" : "Show more"}
        </button>
      ) : null}
    </div>
  );
}

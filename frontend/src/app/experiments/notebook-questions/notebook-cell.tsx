"use client";

import { Lock } from "lucide-react";
import { useState } from "react";
import { PromptText } from "@/components/prompt-text";
import { cn } from "@/lib/utils";
import type { NotebookCell, NotebookQuestion } from "./mock-notebooks";

const ROLE_LABEL: Record<NotebookCell["role"], string> = {
  instructions: "Text",
  setup: "Setup",
  given: "Given",
  task: "Task",
  check: "Self-check",
  hidden_test: "Hidden test",
};

function Code({ code }: { code: string }) {
  return (
    <pre className="overflow-x-auto whitespace-pre font-mono text-[13px] text-foreground leading-6">
      {code}
    </pre>
  );
}

export function NotebookCellView({
  cell,
  question,
}: {
  cell: NotebookCell;
  question: NotebookQuestion;
}) {
  const [showReference, setShowReference] = useState(true);
  const task = cell.taskId ? question.tasks.find((t) => t.id === cell.taskId) : undefined;
  const taskNumber = task ? question.tasks.indexOf(task) + 1 : null;

  if (cell.role === "instructions") {
    return (
      <div className="grid gap-1.5 py-2 sm:grid-cols-[6.5rem_minmax(0,1fr)] sm:gap-3">
        <div className="text-muted-foreground text-xs sm:pt-1">{ROLE_LABEL.instructions}</div>
        <PromptText text={cell.source} className="text-sm leading-7" />
      </div>
    );
  }

  const isTask = cell.role === "task";
  const isHidden = cell.role === "hidden_test";

  return (
    <div className="grid gap-1.5 py-2 sm:grid-cols-[6.5rem_minmax(0,1fr)] sm:gap-3">
      <div className="flex items-baseline gap-2 sm:block sm:space-y-0.5 sm:pt-2.5">
        <div
          className={cn(
            "flex items-center gap-1 font-medium text-xs",
            isTask ? "text-primary" : "text-muted-foreground",
          )}
        >
          {isHidden ? <Lock className="size-3" /> : null}
          {ROLE_LABEL[cell.role]}
          {isTask && taskNumber ? ` ${taskNumber}` : null}
        </div>
        {task && !isTask ? (
          <div className="text-[11px] text-muted-foreground">Task {taskNumber}</div>
        ) : null}
      </div>

      <div
        className={cn(
          "min-w-0 rounded-md border",
          isTask && "border-primary/40",
          isHidden && "border-dashed bg-muted/30",
          !isTask && !isHidden && "bg-muted/40",
        )}
      >
        {isTask ? (
          <div className="flex items-center justify-between gap-2 border-border/70 border-b px-3 py-1.5">
            <span className="text-muted-foreground text-xs">{task?.concept}</span>
            <fieldset className="flex rounded-md border text-xs">
              <legend className="sr-only">Task code</legend>
              {(["Reference", "Starter"] as const).map((label) => {
                const active = (label === "Reference") === showReference;
                return (
                  <button
                    key={label}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setShowReference(label === "Reference")}
                    className={cn(
                      "px-2 py-0.5 first:rounded-l-md last:rounded-r-md",
                      active ? "bg-muted font-medium text-foreground" : "text-muted-foreground",
                    )}
                  >
                    {label}
                  </button>
                );
              })}
            </fieldset>
          </div>
        ) : null}
        {isHidden ? (
          <div className="border-border/70 border-b border-dashed px-3 py-1.5 text-muted-foreground text-xs">
            Not in the student notebook
          </div>
        ) : null}
        <div className="px-3 py-2">
          <Code code={isTask && showReference ? cell.reference : cell.source} />
        </div>
      </div>
    </div>
  );
}

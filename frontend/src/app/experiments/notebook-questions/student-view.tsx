"use client";

import { CheckCircle2, CircleDashed, Download, FileUp, TriangleAlert, XCircle } from "lucide-react";
import { useRef, useState } from "react";
import { PromptText } from "@/components/prompt-text";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { downloadStudentNotebook } from "./download";
import type { NotebookQuestion } from "./mock-notebooks";
import {
  gradeSubmission,
  NotebookReadError,
  parseNotebook,
  type Submission,
  type TaskOutcome,
} from "./notebook-model";

export interface StudentResult {
  fileName: string;
  submission?: Submission;
  error?: string;
}

const STATUS: Record<TaskOutcome["status"], { label: string; icon: typeof CheckCircle2; tone: string }> = {
  passed: { label: "Passed", icon: CheckCircle2, tone: "text-emerald-600" },
  failed: { label: "Failed", icon: XCircle, tone: "text-destructive" },
  not_attempted: { label: "Not attempted", icon: CircleDashed, tone: "text-muted-foreground" },
  not_found: { label: "Cell not found", icon: TriangleAlert, tone: "text-amber-600" },
};

function Step({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-3">
      <h3 className="flex items-center gap-2 font-medium text-foreground text-sm">
        <span className="flex size-5 items-center justify-center rounded-full border text-muted-foreground text-xs">
          {n}
        </span>
        {title}
      </h3>
      <div className="pl-7">{children}</div>
    </section>
  );
}

function TaskRow({ outcome, question }: { outcome: TaskOutcome; question: NotebookQuestion }) {
  const index = question.tasks.findIndex((t) => t.id === outcome.taskId);
  const task = question.tasks[index];
  const status = STATUS[outcome.status];
  const Icon = status.icon;
  return (
    <li className="flex gap-3 py-3">
      <Icon className={cn("mt-0.5 size-4 shrink-0", status.tone)} />
      <div className="min-w-0 flex-1 space-y-1">
        <div className="flex flex-wrap items-baseline justify-between gap-x-3">
          <span className="font-medium text-foreground text-sm">
            Task {index + 1} · {task.label}
          </span>
          <span className={cn("text-xs", status.tone)}>{status.label}</span>
        </div>
        {outcome.failure ? (
          <p className="text-muted-foreground text-sm">
            <code className="font-mono text-foreground text-xs">{outcome.failure.test}</code>:{" "}
            {outcome.failure.message}
          </p>
        ) : null}
        {outcome.status === "not_found" ? (
          <p className="text-muted-foreground text-sm">
            Download a fresh notebook, paste your Task {index + 1} code into it, and upload again.
          </p>
        ) : null}
        {outcome.match === "metadata" ? (
          <p className="text-muted-foreground text-xs">Found by cell tag; the TASK line was removed.</p>
        ) : null}
        {outcome.guessed ? (
          <p className="text-amber-700 text-xs">Prototype: result guessed, code was not run.</p>
        ) : null}
      </div>
    </li>
  );
}

export function StudentView({
  question,
  number,
  result,
  onResult,
}: {
  question: NotebookQuestion;
  number: number;
  result: StudentResult | null;
  onResult: (result: StudentResult | null) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const readFile = async (file: File) => {
    try {
      const nb = parseNotebook(await file.text());
      onResult({ fileName: file.name, submission: gradeSubmission(question, nb) });
    } catch (error) {
      const message = error instanceof NotebookReadError ? error.message : "Could not read file.";
      onResult({ fileName: file.name, error: message });
    }
  };

  const submission = result?.submission;
  const passed = submission?.outcomes.filter((o) => o.status === "passed").length ?? 0;

  return (
    <div className="overflow-hidden rounded-xl border bg-card">
      <header className="space-y-1 border-b px-6 py-5">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="font-semibold text-foreground text-xl">Question {number}</h2>
          <Badge variant="outline">{question.difficulty}</Badge>
          <Badge variant="secondary">Notebook</Badge>
        </div>
        <div className="text-muted-foreground text-sm">
          {question.subject} · {question.subtopic}
        </div>
      </header>

      <div className="grid gap-8 px-6 py-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="min-w-0 space-y-5">
          <div className="space-y-2">
            <h3 className="font-semibold text-foreground">{question.title}</h3>
            <PromptText text={question.summary} className="text-[0.95rem] leading-7" />
          </div>
          <ol className="divide-y rounded-lg border">
            {question.tasks.map((task, i) => (
              <li key={task.id} className="flex items-baseline gap-3 px-4 py-2.5 text-sm">
                <span className="font-mono text-muted-foreground text-xs">{i + 1}</span>
                <span className="text-foreground">{task.label}</span>
              </li>
            ))}
          </ol>

          {submission ? (
            <section className="space-y-2" aria-live="polite">
              <div className="flex items-baseline justify-between gap-3">
                <h3 className="font-semibold text-foreground">
                  {passed} of {submission.outcomes.length} tasks passed
                </h3>
                <span className="truncate text-muted-foreground text-xs">{result?.fileName}</span>
              </div>
              <ul className="divide-y border-y">
                {submission.outcomes.map((outcome) => (
                  <TaskRow key={outcome.taskId} outcome={outcome} question={question} />
                ))}
              </ul>
              {submission.stripped.length > 0 ? (
                <details className="text-muted-foreground text-sm">
                  <summary className="cursor-pointer">
                    Skipped {submission.stripped.length} Colab-only line
                    {submission.stripped.length === 1 ? "" : "s"}
                  </summary>
                  <pre className="mt-2 rounded-md bg-muted/50 px-3 py-2 font-mono text-xs">
                    {submission.stripped.join("\n")}
                  </pre>
                </details>
              ) : null}
            </section>
          ) : null}
        </div>

        <div className="space-y-6">
          <Step n={1} title="Work in Colab">
            <div className="space-y-2">
              <Button className="w-full" onClick={() => downloadStudentNotebook(question)}>
                <Download />
                Download notebook
              </Button>
              <p className="text-muted-foreground text-xs">
                In Colab: File → Upload notebook.
              </p>
            </div>
          </Step>

          <Step n={2} title="Submit">
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragging(false);
                const file = e.dataTransfer.files[0];
                if (file) void readFile(file);
              }}
              className={cn(
                "flex w-full flex-col items-center gap-1.5 rounded-lg border border-dashed px-4 py-6 text-sm transition-colors",
                dragging ? "border-primary bg-primary/5" : "hover:bg-muted/50",
              )}
            >
              <FileUp className="size-5 text-muted-foreground" />
              <span className="font-medium text-foreground">
                {submission ? "Upload again" : "Upload .ipynb"}
              </span>
              <span className="text-muted-foreground text-xs">From Colab: File → Download → .ipynb</span>
            </button>
            <input
              ref={inputRef}
              type="file"
              accept=".ipynb,application/x-ipynb+json,application/json"
              className="sr-only"
              aria-label="Notebook file"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void readFile(file);
                e.target.value = "";
              }}
            />
            {result?.error ? (
              <p className="mt-2 flex gap-2 text-destructive text-sm" role="alert">
                <XCircle className="mt-0.5 size-4 shrink-0" />
                {result.error}
              </p>
            ) : null}
          </Step>
        </div>
      </div>
    </div>
  );
}

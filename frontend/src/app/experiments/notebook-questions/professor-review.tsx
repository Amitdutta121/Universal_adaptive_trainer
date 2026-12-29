"use client";

import { CheckCircle2, Download, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { downloadStudentNotebook } from "./download";
import type { NotebookQuestion } from "./mock-notebooks";
import { NotebookCellView } from "./notebook-cell";

function SideSection({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-2">
      <h3 className="font-medium text-muted-foreground text-xs">{title}</h3>
      {children}
    </section>
  );
}

export function ProfessorReview({ question }: { question: NotebookQuestion }) {
  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_17rem]">
      <div className="min-w-0 space-y-4">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="font-semibold text-foreground text-lg">{question.title}</h2>
            <Badge variant="outline">{question.difficulty}</Badge>
            <Badge variant="secondary">Notebook</Badge>
          </div>
          <div className="text-muted-foreground text-sm">
            {question.subject} · {question.subtopic}
          </div>
        </div>
        <div className="divide-y divide-border/60">
          {question.cells.map((cell) => (
            <NotebookCellView key={cell.id} cell={cell} question={question} />
          ))}
        </div>
      </div>

      <aside className="space-y-6 lg:sticky lg:top-6 lg:self-start">
        <SideSection title="Tasks">
          <ol className="space-y-2">
            {question.tasks.map((task, i) => (
              <li key={task.id} className="text-sm">
                <div className="font-medium text-foreground">
                  {i + 1}. {task.label}
                </div>
                <div className="text-muted-foreground text-xs">
                  {task.concept} · {task.hiddenTests} hidden test
                  {task.hiddenTests === 1 ? "" : "s"}
                </div>
              </li>
            ))}
          </ol>
        </SideSection>

        <SideSection title="Checks">
          <ul className="space-y-1.5">
            {question.checks.map((check) => (
              <li key={check.label} className="flex gap-2 text-sm">
                {check.ok ? (
                  <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-emerald-600" />
                ) : (
                  <XCircle className="mt-0.5 size-4 shrink-0 text-destructive" />
                )}
                <span>{check.label}</span>
              </li>
            ))}
          </ul>
        </SideSection>

        <SideSection title="Packages">
          <div className="flex flex-wrap gap-1.5">
            {question.packages.length > 0 ? (
              question.packages.map((pkg) => (
                <Badge key={pkg} variant="outline" className="font-mono">
                  {pkg}
                </Badge>
              ))
            ) : (
              <span className="text-muted-foreground text-sm">Standard library</span>
            )}
          </div>
        </SideSection>

        <Button variant="outline" className="w-full" onClick={() => downloadStudentNotebook(question)}>
          <Download />
          Student notebook
        </Button>
      </aside>
    </div>
  );
}

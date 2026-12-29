"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";
import { NOTEBOOK_QUESTIONS } from "./mock-notebooks";
import { gradeSubmission, SAMPLES, type SampleId, sampleNotebook } from "./notebook-model";
import { ProfessorReview } from "./professor-review";
import { type StudentResult, StudentView } from "./student-view";

type View = "professor" | "student";

const VIEWS: { id: View; label: string }[] = [
  { id: "professor", label: "Professor review" },
  { id: "student", label: "Student" },
];

export function NotebookQuestionsExperience() {
  const [view, setView] = useState<View>("professor");
  const [index, setIndex] = useState(0);
  const [result, setResult] = useState<StudentResult | null>(null);
  const question = NOTEBOOK_QUESTIONS[index];

  const pickQuestion = (i: number) => {
    setIndex(i);
    setResult(null);
  };
  const runSample = (id: SampleId) => {
    const label = SAMPLES.find((s) => s.id === id)?.label ?? id;
    setView("student");
    setResult({
      fileName: `sample: ${label.toLowerCase()}`,
      submission: gradeSubmission(question, sampleNotebook(question, id)),
    });
  };

  return (
    <main className="min-h-screen bg-background">
      <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-5">
        <header className="space-y-1">
          <h1 className="font-semibold text-2xl text-foreground">Notebook questions</h1>
          <p className="text-muted-foreground text-sm">Mock data. Grading is simulated.</p>
        </header>

        <div className="flex gap-1 border-border border-b" role="tablist" aria-label="View">
          {VIEWS.map((v) => (
            <button
              key={v.id}
              type="button"
              role="tab"
              aria-selected={view === v.id}
              onClick={() => setView(v.id)}
              className={cn(
                "-mb-px border-b-2 px-3 py-2 font-medium text-sm transition-colors",
                view === v.id
                  ? "border-primary text-foreground"
                  : "border-transparent text-muted-foreground hover:text-foreground",
              )}
            >
              {v.label}
            </button>
          ))}
        </div>

        <nav className="flex flex-wrap gap-1.5" aria-label="Questions">
          {NOTEBOOK_QUESTIONS.map((q, i) => (
            <button
              key={q.id}
              type="button"
              aria-current={i === index ? "true" : undefined}
              onClick={() => pickQuestion(i)}
              className={cn(
                "rounded-full border px-3 py-1 text-sm transition-colors",
                i === index
                  ? "border-primary bg-primary text-primary-foreground"
                  : "border-border bg-card text-foreground hover:bg-muted",
              )}
            >
              {q.title}
              <span className="ml-1.5 opacity-70">
                {q.tasks.length} task{q.tasks.length === 1 ? "" : "s"}
              </span>
            </button>
          ))}
        </nav>

        {view === "professor" ? (
          <ProfessorReview key={question.id} question={question} />
        ) : (
          <StudentView
            key={question.id}
            question={question}
            number={index + 1}
            result={result}
            onResult={setResult}
          />
        )}

        <footer className="flex flex-wrap items-center gap-2 rounded-lg border border-dashed px-4 py-3 text-sm">
          <span className="text-muted-foreground">Prototype · submit a sample:</span>
          {SAMPLES.map((s) => (
            <button
              key={s.id}
              type="button"
              onClick={() => runSample(s.id)}
              className="rounded-md border bg-card px-2.5 py-1 text-foreground hover:bg-muted"
            >
              {s.label}
            </button>
          ))}
        </footer>
      </div>
    </main>
  );
}

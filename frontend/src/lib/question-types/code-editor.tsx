"use client";

import { useEffect, useRef } from "react";
import { codeLanguageLabel } from "@/components/stimulus/code-stimulus";
import { Badge } from "@/components/ui/badge";
import { PythonCodeEditor } from "@/components/python-code";
import { Button } from "@/components/ui/button";
import type { AuthoringReviewProps, AnswerInputProps, QuestionTypeUI } from "./registry";
import { ReferencePanel, TestsPanel } from "./review-panels";
import { RunPanel } from "./run-panel";
import { NoReviewContent } from "./text-answer";

const ANSWER_LABEL = "Your code";

/**
 * The code editor (ADR-086): empty for writing from scratch, or starting from `starter_code`
 * (a stub to complete, a bug to fix), with the code's language beside the label. One editor
 * for every code-writing question, old and new.
 */
export function CodeEditorAnswerInput(props: AnswerInputProps) {
  const { question, value, onChange } = props;
  const starter = question.starter_code ?? "";
  // Seed the editor once per question, and only when it is empty: a resumed or half-written
  // answer is never overwritten.
  const seededFor = useRef<number | null>(null);
  useEffect(() => {
    if (!starter || seededFor.current === question.attempt_id) return;
    seededFor.current = question.attempt_id;
    if (value === "") onChange(starter);
  }, [question.attempt_id, starter, value, onChange]);

  const language = question.code_language;
  const labelId = `answer-${question.attempt_id}-label`;
  const isPython = !language || language === "python";
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span id={labelId} className="font-medium text-foreground text-sm">
          {ANSWER_LABEL}
        </span>
        <div className="flex items-center gap-2">
          {starter && value !== starter ? (
            <Button type="button" variant="ghost" size="sm" onClick={() => onChange(starter)}>
              Reset to starter code
            </Button>
          ) : null}
          {language ? (
            <Badge variant="outline" data-testid="code-language">
              {codeLanguageLabel(language)}
            </Badge>
          ) : null}
        </div>
      </div>
      <div className="overflow-hidden rounded-[1rem] border border-slate-900/85 bg-slate-950 py-1 focus-within:ring-[3px] focus-within:ring-ring/50">
        <PythonCodeEditor
          value={value}
          onChange={onChange}
          onSubmit={props.onSubmit}
          labelledBy={labelId}
          placeholder="Write your answer here"
          python={isPython}
        />
      </div>
      {props.onRun && isPython ? (
        <RunPanel questionKey={question.attempt_id} code={value} onRun={props.onRun} />
      ) : (
        <p className="text-muted-foreground text-xs">
          Tip: press Ctrl+Enter (⌘+Enter on Mac) to submit without leaving the keyboard.
        </p>
      )}
    </div>
  );
}

/** Reference solution and hidden tests, editable inline. Shared by every code-writing type. */
export function CodeEditorAuthoringReview(props: AuthoringReviewProps) {
  const { detail, isInlineEditing, referenceEdit, onReferenceEdit } = props;
  return (
    <div className="space-y-4">
      <ReferencePanel
        title="Reference solution"
        description="The current stored answer."
        value={referenceEdit}
        isInlineEditing={isInlineEditing}
        onChange={onReferenceEdit}
        missingLabel="Reference solution is missing."
      />
      <TestsPanel
        detail={detail}
        isInlineEditing={isInlineEditing}
        testsEdit={props.testsEdit}
        onTestsEdit={props.onTestsEdit}
      />
    </div>
  );
}

export const codeEditor: QuestionTypeUI = {
  kind: "testable_program",
  hasTests: true,
  label: "Code",
  shortLabel: "Code",
  answerLabel: ANSWER_LABEL,
  AnswerInput: CodeEditorAnswerInput,
  ReviewContent: NoReviewContent,
  showReferenceSolution: true,
  AuthoringReview: CodeEditorAuthoringReview,
};

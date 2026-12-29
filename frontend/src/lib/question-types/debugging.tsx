"use client";

import { AlertCircle, CheckCircle2 } from "lucide-react";
import { checkByName } from "@/app/courses/[courseId]/review/review-utils";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import type { AuthoringReviewProps, QuestionTypeUI } from "./registry";
import { ReferencePanel, TestsPanel } from "./review-panels";
import { CodeEditorAnswerInput } from "./code-editor";
import { CODE_ANSWER_LABEL, NoReviewContent } from "./text-answer";

// The broken code is shown under the question, as the student sees it.
function DebuggingAuthoringReview(props: AuthoringReviewProps) {
  const { detail, isInlineEditing, referenceEdit, onReferenceEdit } = props;
  const bugCheck = checkByName(detail.validation_checks, "debug_broken_exhibits_issue");
  return (
    <div className="space-y-4">
      <ReferencePanel
        title="Fixed reference"
        description="The stored repair."
        value={referenceEdit}
        isInlineEditing={isInlineEditing}
        onChange={onReferenceEdit}
        missingLabel="Reference solution is missing."
      />
      <Alert variant={bugCheck?.passed ? "default" : "destructive"}>
        {bugCheck?.passed ? <CheckCircle2 /> : <AlertCircle />}
        <AlertTitle>
          {bugCheck?.passed ? "Bug confirmed" : "Broken code did not exhibit the issue"}
        </AlertTitle>
        <AlertDescription>
          {bugCheck?.evidence ? (
            <p className="whitespace-pre-wrap font-mono text-xs">{bugCheck.evidence}</p>
          ) : (
            <p>{bugCheck?.detail ?? "No deterministic evidence was recorded."}</p>
          )}
        </AlertDescription>
      </Alert>
      <TestsPanel
        detail={detail}
        isInlineEditing={isInlineEditing}
        testsEdit={props.testsEdit}
        onTestsEdit={props.onTestsEdit}
      />
    </div>
  );
}

export const debugging: QuestionTypeUI = {
  showsCode: true,
  kind: "testable_program",
  hasTests: true,
  label: "Debugging",
  shortLabel: "Debugging",
  answerLabel: CODE_ANSWER_LABEL,
  AnswerInput: CodeEditorAnswerInput,
  ReviewContent: NoReviewContent,
  showReferenceSolution: true,
  AuthoringReview: DebuggingAuthoringReview,
};

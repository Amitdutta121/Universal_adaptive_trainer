"use client";

import { occurrenceKeys, presentText } from "@/app/courses/[courseId]/review/review-utils";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { AuthoringReviewProps, QuestionTypeUI } from "./registry";
import { ReferencePanel, TestsPanel } from "./review-panels";
import { CodeEditorAnswerInput } from "./code-editor";
import { CODE_ANSWER_LABEL, NoReviewContent } from "./text-answer";

function computeAddedLines(stub: string, reference: string) {
  const stubLines = stub.replace(/\r\n/g, "\n").split("\n");
  const referenceLines = reference.replace(/\r\n/g, "\n").split("\n");
  const added = new Set<number>();
  let stubIndex = 0;

  referenceLines.forEach((line, index) => {
    if (stubIndex < stubLines.length && line === stubLines[stubIndex]) {
      stubIndex += 1;
      return;
    }
    added.add(index);
  });

  return { stubLines, referenceLines, addedCount: added.size, added };
}

// The stub is shown under the question, as the student sees it; the key here marks the lines
// it adds over the stub.
function ReferenceOverStub({ stub, reference }: { stub: string; reference: string }) {
  const { referenceLines, addedCount, added } = computeAddedLines(stub, reference);
  const referenceKeys = occurrenceKeys(referenceLines, (line) => line);

  return (
    <Card size="sm" className="review-panel border">
      <CardHeader>
        <div className="flex items-center justify-between gap-3">
          <CardTitle>Reference solution</CardTitle>
          <span className="review-diff-meta">
            +{addedCount} {addedCount === 1 ? "line" : "lines"} over the stub
          </span>
        </div>
      </CardHeader>
      <CardContent>
        <div className="review-diff-shell">
          <pre className="review-diff-code">
            {referenceLines.map((line, index) => (
              <div
                key={`ref-${referenceKeys[index]}`}
                className={
                  added.has(index) ? "review-diff-line review-diff-line-added" : "review-diff-line"
                }
              >
                {line || " "}
              </div>
            ))}
          </pre>
        </div>
      </CardContent>
    </Card>
  );
}

function CodeCompletionAuthoringReview(props: AuthoringReviewProps) {
  const { detail, isInlineEditing, referenceEdit, onReferenceEdit } = props;
  const stub = presentText(detail.content?.code);
  return (
    <div className="space-y-4">
      {!isInlineEditing && stub && referenceEdit ? (
        <ReferenceOverStub stub={stub} reference={referenceEdit} />
      ) : (
        <ReferencePanel
          title="Reference solution"
          description="The full key."
          value={referenceEdit}
          isInlineEditing={isInlineEditing}
          onChange={onReferenceEdit}
          missingLabel="Reference solution is missing."
        />
      )}
      <TestsPanel
        detail={detail}
        isInlineEditing={isInlineEditing}
        testsEdit={props.testsEdit}
        onTestsEdit={props.onTestsEdit}
      />
    </div>
  );
}

export const codeCompletion: QuestionTypeUI = {
  showsCode: true,
  kind: "testable_program",
  hasTests: true,
  label: "Code completion",
  shortLabel: "Completion",
  answerLabel: CODE_ANSWER_LABEL,
  AnswerInput: CodeEditorAnswerInput,
  ReviewContent: NoReviewContent,
  showReferenceSolution: true,
  AuthoringReview: CodeCompletionAuthoringReview,
};

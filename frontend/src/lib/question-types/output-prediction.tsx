"use client";

import {
  CodeBlock,
  ReviewChip,
  statusTone,
} from "@/app/courses/[courseId]/review/components/review-primitives";
import { checkByName } from "@/app/courses/[courseId]/review/review-utils";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type {
  AnswerInputProps,
  AuthoringReviewProps,
  QuestionTypeUI,
  ReviewContentProps,
} from "./registry";
import { ExpectedAnswerReview } from "./short-text";
import { TextAnswerInput } from "./text-answer";

const ANSWER_LABEL = "Your answer";

function OutputPredictionAnswerInput(props: AnswerInputProps) {
  return (
    <TextAnswerInput {...props} label={ANSWER_LABEL} rows={6} placeholder="Type the exact output" />
  );
}

// Expected stdout side by side with what the student actually typed.
function OutputPredictionReview(props: ReviewContentProps) {
  return (
    <ExpectedAnswerReview {...props} expectedLabel="Expected output" submittedLabel="Your output" />
  );
}

function OutputPredictionAuthoringReview({ detail }: AuthoringReviewProps) {
  const observed = checkByName(detail.validation_checks, "expected_output_verified");
  return (
    <div className="space-y-4">
      <Card size="sm" className="review-panel border">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            Output when run
            <ReviewChip tone={statusTone(observed?.passed)}>
              {observed?.passed ? "matches the key" : observed ? "differs from the key" : "not run"}
            </ReviewChip>
          </CardTitle>
        </CardHeader>
        {observed?.evidence ? (
          <CardContent>
            <CodeBlock>{observed.evidence}</CodeBlock>
          </CardContent>
        ) : null}
      </Card>
    </div>
  );
}

export const outputPrediction: QuestionTypeUI = {
  showsCode: true,
  kind: "testable_program",
  label: "Output prediction",
  shortLabel: "Output",
  answerLabel: ANSWER_LABEL,
  AnswerInput: OutputPredictionAnswerInput,
  ReviewContent: OutputPredictionReview,
  AuthoringReview: OutputPredictionAuthoringReview,
};

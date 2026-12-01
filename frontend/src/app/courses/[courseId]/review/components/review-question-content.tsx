"use client";

import { QuestionBody } from "@/components/question-body";
import { QuestionCode } from "@/components/question-code";
import { QuestionFigureCopies } from "@/components/question-figure-copies";
import { QuestionFigureEditor } from "@/components/question-figure-editor";
import { asStimulus } from "@/components/stimulus/stimulus-renderer";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import type { QuestionDetail, QuestionFigure } from "@/lib/api/types";
import {
  type AuthoringReviewProps,
  questionTypeUI,
  questionUI,
} from "@/lib/question-types/registry";
import { ExplanationPanel } from "@/lib/question-types/review-panels";
import { CodeBlock, ReviewChip } from "./review-primitives";

type ReviewQuestionContentProps = AuthoringReviewProps;

/** The UI of the question under review: by response for a blueprint question (ADR-086). */
function detailUI(detail: QuestionDetail) {
  return questionUI({
    blueprint_id: detail.question.blueprint_id,
    response_type: detail.question.response_type,
    question_type: detail.question.question_type,
    content: detail.content,
  });
}

/** The deterministic checks' verdict as one chip ("4/4 checks"), or nothing before any ran. */
function VerificationChip({ detail }: { detail: QuestionDetail }) {
  const checks = detail.validation_checks;
  if (checks.length === 0) return null;
  const passed = checks.filter((check) => check.passed).length;
  return (
    <ReviewChip tone={passed === checks.length ? "ok" : "critical"}>
      {passed}/{checks.length} checks
    </ReviewChip>
  );
}

export function ReviewQuestionSurface({
  detail,
  isInlineEditing,
  promptEdit,
  onPromptEdit,
  figureEdit = null,
  onFigureEdit,
  onFigureError,
}: Pick<ReviewQuestionContentProps, "detail" | "isInlineEditing" | "promptEdit" | "onPromptEdit"> & {
  figureEdit?: QuestionFigure | null;
  onFigureEdit?: (figure: QuestionFigure) => void;
  onFigureError?: (message: string | null) => void;
}) {
  return (
    <Card className="review-panel border">
      <CardHeader>
        <div className="review-eyebrow">Question surface</div>
        <CardTitle className="flex flex-wrap items-center gap-2">
          <span>Question {detail.question.id}</span>
          <ReviewChip>{detail.question.difficulty}</ReviewChip>
          {detail.question.blueprint_id ? (
            <ReviewChip tone="accent">
              <span className="font-mono" data-testid="blueprint-id">
                {detail.question.blueprint_id}
              </span>
            </ReviewChip>
          ) : (
            <ReviewChip tone="accent">
              {detail.question.question_type ?? detail.question.kind}
            </ReviewChip>
          )}
          <VerificationChip detail={detail} />
          {detail.question.live_generated ? <ReviewChip tone="warn">Live</ReviewChip> : null}
        </CardTitle>
        <CardDescription>
          {detail.taxonomy.topic} - {detail.taxonomy.subtopics.join(", ")}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {isInlineEditing ? (
          <>
            <Textarea
              rows={7}
              value={promptEdit}
              onChange={(event) => onPromptEdit(event.target.value)}
              className="review-textarea"
            />
            {figureEdit && onFigureEdit && onFigureError ? (
              <QuestionFigureEditor
                key={detail.question.id}
                figure={figureEdit}
                onChange={onFigureEdit}
                onError={onFigureError}
              />
            ) : null}
          </>
        ) : (
          <QuestionBody
            prompt={detail.question.prompt}
            stimulus={asStimulus(detail.content?.stimulus)}
            figure={detail.question.figure}
            promptClassName="text-[15px] text-[var(--review-foreground)]"
          />
        )}
        {questionTypeUI(detail.question.question_type)?.showsCode &&
        typeof detail.content?.code === "string" ? (
          <QuestionCode code={detail.content.code} />
        ) : null}
        <QuestionFigureCopies detail={detail} />
      </CardContent>
    </Card>
  );
}

/**
 * The answer side of the review page. Every type gets the same three parts, in order:
 *
 * 1. the answer key, rendered by the type's own student `ReviewContent` (what a student sees
 *    after answering), so the professor reviews exactly what students will read;
 * 2. the type's `AuthoringReview`: reviewer-only parts (code given to the student, reference
 *    solution, tests, checks) and the inline edit fields;
 * 3. the explanation.
 *
 * Types with no student key view (the code-writing ones) skip part 1; their key is the
 * reference solution, shown by `AuthoringReview`.
 */
export function ReviewQuestionContent(props: ReviewQuestionContentProps) {
  const { detail, referenceEdit } = props;
  const typeUI = detailUI(detail);
  if (typeUI) {
    return (
      <div className="space-y-4">
        <Card
          size="sm"
          className="review-panel border has-[[data-answer-key]:empty]:hidden"
          data-testid="answer-key"
        >
          <CardHeader>
            <CardTitle>Answer key</CardTitle>
          </CardHeader>
          <CardContent data-answer-key>
            <typeUI.ReviewContent content={detail.content ?? {}} />
          </CardContent>
        </Card>
        <typeUI.AuthoringReview {...props} />
        <ExplanationPanel detail={detail} />
      </div>
    );
  }

  return (
    <Card className="review-panel border">
      <CardHeader>
        <CardTitle>Question body</CardTitle>
        <CardDescription>This question has no specialized renderer yet.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <QuestionBody
          prompt={detail.question.prompt}
          stimulus={asStimulus(detail.content?.stimulus)}
          figure={detail.question.figure}
          promptClassName="text-[14px]"
        />
        {referenceEdit ? <CodeBlock>{referenceEdit}</CodeBlock> : null}
      </CardContent>
    </Card>
  );
}

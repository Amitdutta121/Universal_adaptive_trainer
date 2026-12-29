"use client";

import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  CircleDashed,
  Flame,
  Lightbulb,
  Loader2,
  Sparkles,
  Target,
  XCircle,
} from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { PythonCodeView } from "@/components/python-code";
import { QueryError, TableSkeleton } from "@/components/query-state";
import { QuestionBody } from "@/components/question-body";
import { QuestionCode } from "@/components/question-code";
import { QuestionExplanation } from "@/components/question-explanation";
import { asStimulus, promptStimulus } from "@/components/stimulus/stimulus-renderer";
import { StudentBrand } from "@/components/student-brand";
import { StudentTutorialBlocks } from "@/components/tutorial/student-tutorial-blocks";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { useIsHeaderMode } from "@/lib/api/auth";
import { ApiError } from "@/lib/api/client";
import {
  runAttemptCode,
  useAnswerAttempt,
  useAttemptReview,
  useEndTrainingSession,
  useNextQuestion,
  useRequestLiveQuestion,
  useStartTrainingSession,
  useTrainingSession,
  useTrainingSessionProgress,
} from "@/lib/api/queries";
import type {
  AnsweredOut,
  AttemptOut,
  QuestionDetail,
  ServedQuestionOut,
  StudentProgressOut,
} from "@/lib/api/types";
import { questionUI, questionTypeLabel as registryTypeLabel } from "@/lib/question-types/registry";
import { CodeAnswerInput } from "@/lib/question-types/text-answer";
import { cn } from "@/lib/utils";
import { studyCourseForStudent } from "../../../study/study-progress";

// Color/urgency bucket for a 0-100 score: full credit, partial credit, or none.
function scoreTone(score: number) {
  if (score >= 100) return "success";
  if (score > 0) return "warn";
  return "error";
}

// Human label for the same 0-100 score the tone above colors.
function formatResultLabel(score: number) {
  if (score >= 100) return "Correct";
  if (score > 0) return "Partly correct";
  return "Incorrect";
}

// Icon paired with the tone/label above for the result banner.
function resultIcon(score: number) {
  if (score >= 100) return CheckCircle2;
  if (score > 0) return CircleDashed;
  return XCircle;
}

// Localized, human-readable timestamp for session/attempt display.
function learnerDate(value: string) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

// The registry's display name ("Numeric response"), the same label the Studio shows.
function questionTypeLabel(questionType: ServedQuestionOut["question_type"]) {
  return questionType ? registryTypeLabel(questionType) : "";
}

// Same tone bucketing as `scoreTone`, but for a past attempt that may still
// be open (unscored), which `scoreTone` has no case for.
function attemptTone(attempt: AttemptOut) {
  if (attempt.score === null) return "current";
  if (attempt.score >= 100) return "success";
  if (attempt.score > 0) return "warn";
  return "error";
}

// BKT's p_known is a 0-1 probability; clamp defensively before feeding a
// Progress bar, which expects 0-100.
function masteryPercent(value: number) {
  return Math.max(0, Math.min(100, value * 100));
}

// Weakness is likewise stored as 0-1 (see INITIAL_SUBTOPIC_WEAKNESS in
// app/domain/mastery.py), so the same clamp-and-scale applies.
function weaknessPercent(value: number) {
  return Math.max(0, Math.min(100, value * 100));
}

/**
 * The stored ``content`` dict carries the answer key -- ``correct_option_index``,
 * ``correct_answer``, ``expected_output``, ``correct_order`` -- which is why the
 * student-facing serve schema never publishes it (see `ServedQuestionOut`). Once a
 * question is answered there is nothing left to protect, so this same field is
 * read back here to show the student what was actually correct.
 */
function answerKeyContent(detail: QuestionDetail): Record<string, unknown> {
  return (detail.content ?? {}) as Record<string, unknown>;
}

// The author's explanation for a discrete question -- the same string the
// scorer hands back as `detail` at answer time (see `_explanation` in
// app/adaptive/scoring.py). Executable types have no stored explanation;
// their feedback was live test evidence and is not retained per attempt.
function explanationText(content: Record<string, unknown>): string | null {
  const text = content.explanation;
  return typeof text === "string" && text.trim() !== "" ? text : null;
}

// A focused topic is complete at this mastery; mirrors TOPIC_ADVANCE_CEILING in
// app/domain/mastery.py (ADR-094).
const TOPIC_MASTERED = 0.95;

// Decode a Python `repr()` string literal ('...' or "...") back to its text.
function decodePythonRepr(literal: string): string {
  return literal.slice(1, -1).replace(/\\(x[0-9a-fA-F]{2}|.)/g, (_, code: string) => {
    if (code.startsWith("x") && code.length === 3) {
      return String.fromCharCode(Number.parseInt(code.slice(1), 16));
    }
    return { n: "\n", t: "\t", r: "\r", "\\": "\\", "'": "'", '"': '"' }[code] ?? `\\${code}`;
  });
}

const PY_STRING = String.raw`('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")`;
// The grader's stdout feedback (graders/python.py, app/question_types/_shared.py).
const STDOUT_MISMATCH = new RegExp(
  String.raw`^(?:Test (\d+): )?stdout mismatch; expected ${PY_STRING}, got ${PY_STRING}\.?$`,
  "s",
);

type StdoutMismatch = { test: string | null; expected: string; actual: string };

export function parseStdoutMismatch(detail: string): StdoutMismatch | null {
  const match = STDOUT_MISMATCH.exec(detail.trim());
  if (!match) return null;
  return {
    test: match[1] ?? null,
    expected: decodePythonRepr(match[2]),
    actual: decodePythonRepr(match[3]),
  };
}

// Expected vs actual output side by side, with the student's differing lines marked.
function OutputComparison({ mismatch }: { mismatch: StdoutMismatch }) {
  const expectedLines = mismatch.expected.split("\n");
  const actualLines = mismatch.actual.split("\n");
  const pane =
    "min-h-12 rounded-[0.9rem] border border-border/70 bg-muted/20 py-3 font-mono text-[13px] leading-6";
  return (
    <div className="space-y-2">
      <div className="font-medium text-foreground text-sm">
        {mismatch.test ? `Test ${mismatch.test}: output didn't match` : "Output didn't match"}
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="space-y-1.5">
          <div className="text-muted-foreground text-xs">Expected</div>
          <pre className={pane}>
            {expectedLines.map((line, index) => (
              // biome-ignore lint/suspicious/noArrayIndexKey: lines are positional
              <div key={index} className="px-4">
                {line || " "}
              </div>
            ))}
          </pre>
        </div>
        <div className="space-y-1.5">
          <div className="text-muted-foreground text-xs">Your output</div>
          <pre className={pane}>
            {actualLines.map((line, index) => (
              <div
                // biome-ignore lint/suspicious/noArrayIndexKey: lines are positional
                key={index}
                className={cn(
                  "px-4",
                  line !== expectedLines[index] && "bg-rose-100/80 text-rose-950",
                )}
              >
                {line || " "}
              </div>
            ))}
          </pre>
        </div>
      </div>
    </div>
  );
}

type TestCase = { stdin?: string | null; stdout?: string | null; assert?: string | null };

// The stored tests are a JSON list of {stdin, stdout, assert}; anything else stays as source.
function parseTestCases(tests: string): TestCase[] | null {
  try {
    const parsed: unknown = JSON.parse(tests);
    if (
      Array.isArray(parsed) &&
      parsed.length > 0 &&
      parsed.every((item) => item !== null && typeof item === "object")
    ) {
      return parsed as TestCase[];
    }
  } catch {
    // Not JSON: a pytest-style test source.
  }
  return null;
}

function TestCases({ tests }: { tests: string }) {
  const cases = parseTestCases(tests);
  if (cases === null) {
    return (
      <pre className="overflow-x-auto rounded-[1rem] border border-border/70 bg-muted/20 p-4 font-mono text-[13px] text-foreground leading-6">
        {tests}
      </pre>
    );
  }
  const block =
    "overflow-x-auto whitespace-pre rounded-[0.75rem] border border-border/70 bg-muted/20 px-3 py-2 font-mono text-[13px] leading-6";
  return (
    <ol className="space-y-3">
      {cases.map((testCase, index) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: cases are positional
        <li key={index} className="space-y-2 rounded-[1rem] border border-border/70 p-4">
          <div className="font-medium text-muted-foreground text-xs">Test {index + 1}</div>
          {testCase.stdin ? (
            <div className="space-y-1">
              <div className="text-muted-foreground text-xs">Input</div>
              <pre className={block}>{testCase.stdin}</pre>
            </div>
          ) : null}
          {testCase.stdout != null ? (
            <div className="space-y-1">
              <div className="text-muted-foreground text-xs">Expected output</div>
              <pre className={block}>{testCase.stdout.replace(/\n$/, "") || " "}</pre>
            </div>
          ) : null}
          {testCase.assert ? (
            <div className="space-y-1">
              <div className="text-muted-foreground text-xs">Check</div>
              <pre className={block}>{testCase.assert}</pre>
            </div>
          ) : null}
        </li>
      ))}
    </ol>
  );
}

// Reference solution + test source for the executable question types
// (coding/debugging/code_completion), the one place this pair carries
// information the type-specific reviews above don't already show.
function ReferenceSolutionBlock({ detail }: { detail: QuestionDetail }) {
  return (
    <>
      {detail.reference_solution ? (
        <div className="space-y-2">
          <div className="font-medium text-foreground text-sm">Reference solution</div>
          <div className="overflow-hidden rounded-[1rem] border border-border/70 bg-slate-950">
            <PythonCodeView code={detail.reference_solution} />
          </div>
        </div>
      ) : null}

      {detail.tests ? (
        <div className="space-y-2">
          <div className="font-medium text-foreground text-sm">Tests</div>
          <TestCases tests={detail.tests} />
        </div>
      ) : null}
    </>
  );
}

/**
 * What was actually correct, read back from an answered question. Shared by the
 * in-flow result card (which also knows what the student submitted) and the past
 * question sheet (which only knows the question, not the historical submission).
 */
function AnswerReview({
  detail,
  submittedAnswer,
}: {
  detail: QuestionDetail;
  submittedAnswer?: string;
}) {
  const content = answerKeyContent(detail);
  const questionType = detail.question.question_type;
  const typeUI = questionUI({
    blueprint_id: detail.question.blueprint_id,
    response_type: detail.question.response_type,
    question_type: questionType,
    content,
  });
  // For MCQ / true-false / output-prediction / parsons the stored "reference
  // solution" is just the correct option/answer/order restated -- already shown
  // above by the type-specific review, so showing it again would be redundant.
  // It carries new information only for the executable formats.
  const showReferenceSolution = questionType === null || (typeUI?.showReferenceSolution ?? false);

  return (
    <div className="space-y-4">
      {typeUI ? <typeUI.ReviewContent content={content} submittedAnswer={submittedAnswer} /> : null}
      {showReferenceSolution ? <ReferenceSolutionBlock detail={detail} /> : null}
    </div>
  );
}

// Side panel for revisiting a question from earlier in the session. An
// unanswered attempt still hides its solution (it may be the current
// question, resumed); an answered one gets the same answer-key review as
// the in-flow result card.
function PastQuestionSheet({
  attempt,
  detail,
  isOpen,
  onOpenChange,
  onPrev,
  onNext,
  hasPrev,
  hasNext,
  showSubtopics = true,
}: {
  /** Off in a topic run (ADR-085): students see the topic, never the subtopic. */
  showSubtopics?: boolean;
  attempt: AttemptOut | null;
  detail: QuestionDetail | null;
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  onPrev: () => void;
  onNext: () => void;
  hasPrev: boolean;
  hasNext: boolean;
}) {
  const isAnsweredAttempt = attempt?.score !== null;
  const feedbackText = detail ? explanationText(answerKeyContent(detail)) : null;

  return (
    <Sheet open={isOpen} onOpenChange={onOpenChange}>
      <SheetContent
        side="right"
        className="w-full max-w-2xl overflow-y-auto border-border border-l bg-background p-0 sm:max-w-2xl"
      >
        <SheetHeader className="border-border/70 border-b px-5 py-4">
          <SheetTitle>{attempt ? `Question ${attempt.ordinal}` : "Past question"}</SheetTitle>
          <SheetDescription>
            Review a past question, then close this panel to continue the current session.
          </SheetDescription>
          {/* Step through this run's earlier questions without closing the panel;
              order matches the "Recent questions" list (oldest to newest). */}
          <div className="flex items-center gap-2 pt-1">
            <Button type="button" variant="outline" size="sm" onClick={onPrev} disabled={!hasPrev}>
              <ArrowLeft />
              Previous
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={onNext} disabled={!hasNext}>
              Next
              <ArrowRight />
            </Button>
          </div>
        </SheetHeader>

        <div className="space-y-5 px-5 py-5">
          {attempt ? (
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="outline">Attempt #{attempt.id}</Badge>
              <Badge variant="outline">{attempt.served_difficulty}</Badge>
              {attempt.question_type ? (
                <Badge variant="outline">{questionTypeLabel(attempt.question_type)}</Badge>
              ) : null}
              <Badge
                variant={
                  attempt.score === null
                    ? "outline"
                    : attempt.score >= 100
                      ? "secondary"
                      : attempt.score > 0
                        ? "outline"
                        : "destructive"
                }
              >
                {attempt.score === null ? "Open" : `${attempt.score.toFixed(0)} / 100`}
              </Badge>
            </div>
          ) : null}

          {detail ? (
            <>
              <div className="space-y-2">
                <div className="font-medium text-foreground text-sm">
                  {detail.taxonomy.topic}
                  {showSubtopics && detail.taxonomy.subtopics.length > 0
                    ? ` - ${detail.taxonomy.subtopics.join(", ")}`
                    : ""}
                </div>
                <div className="wrap-anywhere rounded-[1rem] border border-border/70 bg-card/80 px-4 py-4 text-sm">
                  <QuestionBody
                    prompt={detail.question.prompt}
                    stimulus={asStimulus(answerKeyContent(detail).stimulus)}
                    figure={detail.question.figure}
                  />
                </div>
              </div>

              {!isAnsweredAttempt ? (
                <div className="rounded-[1rem] border border-amber-500/25 bg-amber-50 px-4 py-3 text-amber-900 text-sm">
                  This question is still active in the session, so its solution details are hidden.
                </div>
              ) : (
                <>
                  {feedbackText ? (
                    <div className="space-y-1.5">
                      <div className="font-medium text-foreground text-sm">Feedback</div>
                      <QuestionExplanation text={feedbackText} />
                    </div>
                  ) : null}
                  {/* Same review as the in-flow result card, and passing the
                      stored submission marks the learner's own choice beside
                      the correct one. */}
                  <AnswerReview detail={detail} submittedAnswer={attempt?.answer ?? undefined} />
                </>
              )}
            </>
          ) : (
            <div className="text-muted-foreground text-sm">Loading question details…</div>
          )}
        </div>
      </SheetContent>
    </Sheet>
  );
}

// The input widget for the current question, shaped by its question_type:
// radio options for MCQ/true-false, the drag-and-drop composer for Parsons,
// or a free-text box (with a Ctrl/Cmd+Enter shortcut) for everything else.
function AnswerForm({
  question,
  answer,
  onAnswerChange,
  onSubmit,
  submitting,
}: {
  question: ServedQuestionOut;
  answer: string;
  onAnswerChange: (value: string) => void;
  onSubmit: () => void;
  submitting: boolean;
}) {
  const canSubmit = !submitting && answer.trim().length > 0;
  // A type with no built UI (or no type at all) gets the free-text code box.
  const AnswerInput = questionUI(question)?.AnswerInput ?? CodeAnswerInput;

  return (
    <div className="space-y-5">
      <AnswerInput
        question={question}
        value={answer}
        onChange={onAnswerChange}
        onSubmit={onSubmit}
        onRun={(code, stdin) => runAttemptCode(question.attempt_id, code, stdin)}
      />

      <div className="flex flex-col gap-3 rounded-[1.35rem] border border-border/70 bg-white/70 p-4 shadow-[0_18px_38px_-30px_rgb(19_26_28_/_0.26)] backdrop-blur-sm sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <div className="font-medium text-foreground text-sm">Ready to submit?</div>
          <p className="text-muted-foreground text-sm">
            Give it one last look — once submitted, this answer is scored and locked in.
          </p>
        </div>
        <Button
          type="button"
          size="lg"
          disabled={!canSubmit}
          onClick={onSubmit}
          className="min-w-44 rounded-full px-5 shadow-[0_20px_40px_-28px_rgb(20_91_84_/_0.6)]"
        >
          <ArrowRight />
          Submit answer
        </Button>
      </div>
    </div>
  );
}

// The post-submit screen: score, the backend's own feedback text (an
// authored explanation for discrete types, or live test-failure evidence
// for executable ones -- see `score_answer` in app/adaptive/scoring.py),
// the mastery shift, and the answer-key review once it has loaded.
function ResultCard({
  result,
  detail,
  submittedAnswer,
  onNext,
  advancing = false,
  last = false,
}: {
  result: AnsweredOut;
  detail: QuestionDetail | null;
  submittedAnswer: string;
  onNext: () => void;
  advancing?: boolean;
  /** The run's final question: the button leads to the run summary instead. */
  last?: boolean;
}) {
  const mismatch = result.detail ? parseStdoutMismatch(result.detail) : null;
  const tone = scoreTone(result.score);
  const Icon = resultIcon(result.score);
  const badgeVariant =
    tone === "success" ? "secondary" : tone === "warn" ? "outline" : "destructive";
  const toneClasses =
    tone === "success"
      ? "border-emerald-500/25"
      : tone === "warn"
        ? "border-amber-500/25"
        : "border-rose-500/25";

  return (
    <Card
      className={`rounded-[1.5rem] border bg-white/92 shadow-[0_18px_40px_-34px_rgb(19_26_28_/_0.24)] ${toneClasses}`}
    >
      <CardHeader className="gap-4 px-5 py-5 sm:px-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-3">
              <div className="flex items-center gap-3">
                <div className="rounded-full border border-border/70 p-2">
                  <Icon className="size-4" />
                </div>
                <CardTitle className="text-xl">Result</CardTitle>
              </div>
              <Badge variant={badgeVariant} className="rounded-full px-2.5">
                {formatResultLabel(result.score)}
              </Badge>
            </div>
            <div className="flex flex-wrap items-end gap-x-4 gap-y-2">
              <div className="font-heading font-semibold text-4xl text-foreground tracking-[-0.03em]">
                {result.score.toFixed(0)}
                <span className="ml-2 font-medium font-sans text-base text-muted-foreground">
                  / 100
                </span>
              </div>
              {result.total_tests ? (
                <div className="pb-1 text-muted-foreground text-sm">
                  {result.passed_tests} of {result.total_tests} tests passed
                </div>
              ) : null}
            </div>
          </div>
          <Button
            type="button"
            onClick={onNext}
            disabled={advancing}
            className="rounded-full px-4 sm:self-end"
          >
            {advancing ? <Loader2 className="animate-spin" /> : <ArrowRight />}
            {advancing ? "Preparing next question" : last ? "See your summary" : "Next question"}
          </Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-5 px-5 pb-5 sm:px-6">
        {mismatch ? (
          <OutputComparison mismatch={mismatch} />
        ) : result.detail ? (
          <div className="space-y-1.5">
            <div className="font-medium text-foreground text-sm">Feedback</div>
            <pre className="overflow-x-auto whitespace-pre-wrap text-foreground text-sm leading-7">
              {result.detail}
            </pre>
          </div>
        ) : null}

        {result.mastery_before !== null && result.mastery_after !== null ? (
          <div className="space-y-2.5">
            <div className="flex items-center justify-between gap-3">
              <span className="font-medium text-foreground text-sm">Topic mastery</span>
              <span className="text-muted-foreground text-sm">
                {result.mastery_before.toFixed(3)} to{" "}
                <strong className="text-foreground">{result.mastery_after.toFixed(3)}</strong>
              </span>
            </div>
            <Progress
              value={Math.max(0, Math.min(100, result.mastery_after * 100))}
              className="h-2"
            />
          </div>
        ) : null}

        <div className="space-y-3 border-border/60 border-t pt-4">
          <div className="flex items-center gap-2 font-medium text-foreground text-sm">
            <Lightbulb className="size-4 text-primary" />
            Correct answer
          </div>
          {detail ? (
            <AnswerReview detail={detail} submittedAnswer={submittedAnswer} />
          ) : (
            <p className="text-muted-foreground text-sm">Loading the correct answer…</p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

// A live question has no real progress signal, so the bar is simulated: it
// eases toward 95% (about two thirds there after 20s) and never claims done.
// It is replaced by the question itself the moment /next serves one.
function GeneratingBanner({ title }: { title: string }) {
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    const started = Date.now();
    const timer = window.setInterval(() => setElapsed(Date.now() - started), 400);
    return () => window.clearInterval(timer);
  }, []);
  const percent = 95 * (1 - Math.exp(-elapsed / 20_000));

  return (
    <div
      role="status"
      className="space-y-2.5 rounded-[1.25rem] border border-border/70 bg-white/90 px-5 py-4 shadow-[0_18px_40px_-34px_rgb(19_26_28_/_0.28)]"
    >
      <div className="flex items-center justify-between gap-3 text-sm">
        <span className="flex items-center gap-2 font-medium text-foreground">
          <Loader2 className="size-4 animate-spin text-primary" />
          {title}
        </span>
        <span className="text-muted-foreground tabular-nums">{Math.round(percent)}%</span>
      </div>
      <Progress
        value={percent}
        aria-label="Question generation progress"
        className="h-1.5"
        indicatorClassName="duration-500"
      />
      <p className="text-muted-foreground text-xs">Usually under a minute.</p>
    </div>
  );
}

// This run's served questions as a one-line trail in the run header, oldest
// first so it reads as the run's history. Colour carries the outcome, the
// tooltip and accessible name carry type and score, and a click opens the
// past-question sheet. The open question is outlined, not filled.
function QuestionTrail({
  attempts,
  onSelect,
}: {
  attempts: AttemptOut[];
  onSelect: (attempt: AttemptOut) => void;
}) {
  if (attempts.length === 0) return null;
  return (
    <ol className="flex flex-wrap gap-1.5" aria-label="Recent questions">
      {attempts.map((attempt) => {
        const tone = attemptTone(attempt);
        const label = [
          `Q${attempt.ordinal}`,
          attempt.question_type ? questionTypeLabel(attempt.question_type) : null,
          attempt.score === null ? "in progress" : `${attempt.score.toFixed(0)}/100`,
        ]
          .filter(Boolean)
          .join(" · ");
        return (
          <li key={attempt.id}>
            <button
              type="button"
              title={label}
              aria-label={label}
              onClick={() => onSelect(attempt)}
              className={cn(
                "h-7 min-w-9 rounded-md border px-2 font-medium text-xs tabular-nums transition-colors",
                tone === "success" &&
                  "border-emerald-500/30 bg-emerald-50 text-emerald-900 hover:bg-emerald-100",
                tone === "warn" &&
                  "border-amber-500/30 bg-amber-50 text-amber-900 hover:bg-amber-100",
                tone === "error" && "border-rose-500/30 bg-rose-50 text-rose-900 hover:bg-rose-100",
                tone === "current" &&
                  "border-foreground/30 border-dashed bg-white text-foreground hover:bg-muted",
              )}
            >
              Q{attempt.ordinal}
            </button>
          </li>
        );
      })}
    </ol>
  );
}

// Persistent "why am I getting these questions" panel: overall stats, a
// mastery bar per topic, and the weakest subtopics the roulette in
// app/adaptive/selection.py is currently favoring. All of this comes from
// the same student-progress fetch the session already made for the
// "recent questions" strip -- nothing new to load.
// The run header's mastery strip: the mean topic mastery by default, with the
// per-topic bars and the subtopics the roulette in app/adaptive/selection.py
// is favouring behind "Show more".
function RunMastery({ progress }: { progress: StudentProgressOut }) {
  const [expanded, setExpanded] = useState(false);
  // Highest weakness first: these are the subtopics most likely to be
  // picked next by the weighted roulette.
  const weakestSubtopics = useMemo(
    () => [...progress.subtopics].sort((left, right) => right.weakness - left.weakness).slice(0, 5),
    [progress.subtopics],
  );
  const averageMastery =
    progress.topics.length === 0
      ? null
      : masteryPercent(
          progress.topics.reduce((sum, topic) => sum + topic.p_known, 0) / progress.topics.length,
        );

  return (
    <div className="mt-5 space-y-4 border-border/60 border-t pt-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <span className="font-medium text-foreground text-sm">Topic mastery</span>
        {averageMastery === null ? (
          <span className="text-muted-foreground text-xs">
            Appears once a question has been scored.
          </span>
        ) : (
          <>
            <Progress value={averageMastery} className="h-1.5 min-w-32 flex-1" />
            <span className="text-muted-foreground text-sm">{averageMastery.toFixed(0)}% avg</span>
          </>
        )}
        <Button
          type="button"
          variant="ghost"
          size="sm"
          aria-expanded={expanded}
          onClick={() => setExpanded((open) => !open)}
          className="ml-auto rounded-full"
        >
          {expanded ? "Show less" : "Show more"}
        </Button>
      </div>

      {expanded ? (
        <div className="grid gap-6 md:grid-cols-2">
          <div className="space-y-3">
            <div className="font-medium text-foreground text-sm">By topic</div>
            {progress.topics.length === 0 ? (
              <p className="text-muted-foreground text-xs">No topics scored yet.</p>
            ) : (
              progress.topics.map((topic) => (
                <div key={topic.topic_id} className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-medium text-foreground">{topic.topic_name}</span>
                    <Badge
                      variant={topic.band === "high" ? "secondary" : "outline"}
                      className="text-[10px]"
                    >
                      {topic.band}
                    </Badge>
                  </div>
                  <Progress value={masteryPercent(topic.p_known)} className="h-1.5" />
                </div>
              ))
            )}
          </div>

          <div className="space-y-3">
            <div>
              <div className="font-medium text-foreground text-sm">Focus areas</div>
              <p className="text-muted-foreground text-xs">
                What the adaptive engine is weighting most heavily for you right now.
              </p>
            </div>
            {weakestSubtopics.length === 0 ? (
              <p className="text-muted-foreground text-xs">No weak spots measured yet.</p>
            ) : (
              weakestSubtopics.map((subtopic) => (
                <div key={subtopic.subtopic_id} className="space-y-1.5">
                  <div className="text-xs">
                    <span className="font-medium text-foreground">{subtopic.subtopic_name}</span>
                    <span className="text-muted-foreground"> · {subtopic.topic_name}</span>
                  </div>
                  <Progress value={weaknessPercent(subtopic.weakness)} className="h-1.5" />
                </div>
              ))
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}

// The end of a focused run (ADR-085): how the run went, where the topic's mastery
// stands against the bar that completes it, and what to do next. Ending at the
// question limit is not the same as mastering the topic, so the two are kept apart.
function RunSummary({
  topicName,
  attempts,
  questionLimit,
  onSelect,
  onPracticeAgain,
  practicing,
  practiceError,
  lobbyHref,
}: {
  topicName: string;
  attempts: AttemptOut[];
  questionLimit: number;
  onSelect: (attempt: AttemptOut) => void;
  onPracticeAgain: () => void;
  practicing: boolean;
  practiceError: unknown;
  lobbyHref: Route;
}) {
  const scored = attempts.filter((attempt) => attempt.score !== null);
  const correct = scored.filter((attempt) => (attempt.score ?? 0) >= 100).length;
  const partly = scored.filter(
    (attempt) => (attempt.score ?? 0) > 0 && (attempt.score ?? 0) < 100,
  ).length;
  const average =
    scored.length === 0
      ? null
      : scored.reduce((sum, attempt) => sum + (attempt.score ?? 0), 0) / scored.length;
  // This run's own start and end, not the topic's live state: a later run moves that.
  const startMastery = scored[0]?.mastery_before ?? null;
  const mastery = scored.at(-1)?.mastery_after ?? null;
  const mastered = mastery !== null && mastery >= TOPIC_MASTERED;
  const masteryPct = mastery === null ? null : masteryPercent(mastery);

  const practiceButton = (
    <Button
      type="button"
      variant={mastered ? "outline" : "default"}
      onClick={onPracticeAgain}
      disabled={practicing}
      className="rounded-full px-5"
    >
      {practicing ? <Loader2 className="animate-spin" /> : <Target />}
      Practice {topicName} again
    </Button>
  );
  const nextButton = (
    <Button asChild variant={mastered ? "default" : "outline"} className="rounded-full px-5">
      <Link href={lobbyHref}>
        <ArrowRight />
        {mastered ? "Choose what to learn next" : "Choose another topic"}
      </Link>
    </Button>
  );

  return (
    <section aria-label="Run summary">
      <Card className="rounded-[1.5rem] border-border/70 bg-white/92 shadow-[0_18px_40px_-34px_rgb(19_26_28_/_0.24)]">
        <CardHeader className="gap-2 px-6 pt-6 pb-2">
          <div className="flex items-center gap-2 text-muted-foreground text-sm">
            <CheckCircle2 className="size-4 text-primary" />
            {scored.length} of {questionLimit} questions done
          </div>
          <CardTitle className="text-2xl">{topicName}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-6 px-6 pb-6">
          <dl className="grid grid-cols-3 gap-4 border-border/60 border-b pb-5">
            <div>
              <dt className="text-muted-foreground text-xs">Correct</dt>
              <dd className="font-heading font-semibold text-3xl tabular-nums tracking-[-0.03em]">
                {correct}
                <span className="ml-1 font-medium font-sans text-base text-muted-foreground">
                  / {scored.length}
                </span>
              </dd>
            </div>
            <div>
              <dt className="text-muted-foreground text-xs">Partly correct</dt>
              <dd className="font-heading font-semibold text-3xl tabular-nums tracking-[-0.03em]">
                {partly}
              </dd>
            </div>
            <div>
              <dt className="text-muted-foreground text-xs">Run average</dt>
              <dd className="font-heading font-semibold text-3xl tabular-nums tracking-[-0.03em]">
                {average === null ? "–" : average.toFixed(0)}
                <span className="ml-1 font-medium font-sans text-base text-muted-foreground">
                  /100
                </span>
              </dd>
            </div>
          </dl>

          {masteryPct !== null ? (
            <div className="space-y-2.5">
              <div className="flex items-baseline justify-between gap-3">
                <span className="font-medium text-foreground text-sm">Topic mastery</span>
                <span className="text-sm tabular-nums">
                  {startMastery !== null ? (
                    <span className="text-muted-foreground">
                      {masteryPercent(startMastery).toFixed(0)}% →{" "}
                    </span>
                  ) : null}
                  <strong>{masteryPct.toFixed(0)}%</strong>
                  <span className="text-muted-foreground">
                    {" "}
                    · mastered at {TOPIC_MASTERED * 100}%
                  </span>
                </span>
              </div>
              <div className="relative">
                <Progress value={masteryPct} aria-label="Topic mastery" className="h-2" />
                <div
                  aria-hidden
                  className="absolute -top-1 h-4 w-px bg-foreground/50"
                  style={{ left: `${TOPIC_MASTERED * 100}%` }}
                />
              </div>
              <p className={cn("text-sm", mastered ? "text-emerald-700" : "text-muted-foreground")}>
                {mastered ? "Topic mastered." : "Not mastered yet."}
              </p>
            </div>
          ) : null}

          <div className="space-y-2">
            <div className="font-medium text-foreground text-sm">Questions</div>
            <QuestionTrail attempts={attempts} onSelect={onSelect} />
          </div>

          {practiceError ? <QueryError error={practiceError} /> : null}
          <div className="flex flex-wrap gap-3">
            {mastered ? nextButton : practiceButton}
            {mastered ? practiceButton : nextButton}
          </div>
        </CardContent>
      </Card>
    </section>
  );
}

// The training loop itself: serve a question, take an answer, show the
// result, repeat. `result !== null` is what gates the served-question query
// off and the result card on -- there is deliberately no separate "phase"
// enum, since these two states already say the same thing.
export function StudentSessionScreen({ trainingSessionId }: { trainingSessionId: number }) {
  const router = useRouter();
  const session = useTrainingSession(trainingSessionId);
  const progress = useTrainingSessionProgress(trainingSessionId, {
    enabled: session.data !== undefined,
  });
  const endTrainingSession = useEndTrainingSession();
  const answerAttempt = useAnswerAttempt();
  const requestLiveQuestion = useRequestLiveQuestion();
  const startTrainingSession = useStartTrainingSession();

  const [answer, setAnswer] = useState("");
  const [result, setResult] = useState<AnsweredOut | null>(null);
  // What was actually submitted, captured before `answer` is cleared for the
  // next question -- the result card needs it to show "your answer" next to
  // the correct one.
  const [lastAnswer, setLastAnswer] = useState("");
  // The attempt just answered: after "Next question" the query still holds it until /next
  // returns, and it must not be shown (or submitted) again meanwhile.
  const [answeredAttemptId, setAnsweredAttemptId] = useState<number | null>(null);
  // The just-answered question's position, so its result knows it ended a capped run.
  const [answeredOrdinal, setAnsweredOrdinal] = useState<number | null>(null);
  const [selectedPastAttempt, setSelectedPastAttempt] = useState<AttemptOut | null>(null);
  // "Next question" was clicked: the result stays on screen while /next is
  // asked (and polled, if the question is still being written), and is only
  // swapped out once there is something to show instead.
  const [advancing, setAdvancing] = useState(false);

  const currentQuestion = useNextQuestion(trainingSessionId, {
    enabled: session.data?.ended_at === null && (result === null || advancing),
  });
  const selectedPastQuestion = useAttemptReview(selectedPastAttempt?.id ?? null, {
    enabled: selectedPastAttempt !== null && selectedPastAttempt.score !== null,
  });
  // The just-answered question's full detail (answer key, reference
  // solution), fetched only once there is a result to show it alongside.
  const answeredQuestion = useAttemptReview(result?.attempt_id ?? null, {
    enabled: result !== null,
  });

  // A 404-shaped "nothing left to serve" -- a bank gap, or the student
  // finishing every topic in the curriculum -- is a state to render, not a
  // request failure -- every other query error still falls through to
  // QueryError below.
  const unavailable =
    currentQuestion.error instanceof ApiError &&
    (currentQuestion.error.code === "no_question_available" ||
      currentQuestion.error.code === "question_generating" ||
      currentQuestion.error.code === "curriculum_completed" ||
      currentQuestion.error.code === "focus_completed")
      ? currentQuestion.error
      : null;
  // Recent attempts scoped to this run, oldest first, capped to the last 10
  // so the strip doesn't grow unbounded across a long session.
  const sessionAttempts = useMemo(
    () =>
      (progress.data?.recent_attempts ?? [])
        .filter((attempt) => attempt.session_id === trainingSessionId)
        .sort((left, right) => left.ordinal - right.ordinal)
        .slice(-10),
    [progress.data?.recent_attempts, trainingSessionId],
  );
  // Only the answered ones are safe to revisit -- an open attempt is either
  // the current question or one still being scored.
  const revisitAttempts = useMemo(
    () => sessionAttempts.filter((attempt) => attempt.score !== null),
    [sessionAttempts],
  );
  // Position of the open past-question sheet within this run's attempt list,
  // so its Previous/Next buttons can step through the same ordering the
  // "Recent questions" panel shows.
  const selectedPastIndex = useMemo(
    () => sessionAttempts.findIndex((attempt) => attempt.id === selectedPastAttempt?.id),
    [sessionAttempts, selectedPastAttempt],
  );
  const stepPastAttempt = (offset: number) => {
    if (selectedPastIndex < 0) return;
    const target = sessionAttempts[selectedPastIndex + offset];
    if (target) setSelectedPastAttempt(target);
  };
  // Consecutive strong answers (>=80) counting back from the most recent,
  // stopping at the first miss -- a running streak, not a lifetime best.
  const currentStreak = useMemo(() => {
    let streak = 0;
    for (let index = revisitAttempts.length - 1; index >= 0; index -= 1) {
      const score = revisitAttempts[index].score;
      if (score !== null && score >= 80) {
        streak += 1;
      } else {
        break;
      }
    }
    return streak;
  }, [revisitAttempts]);

  // `data` outlives a later failed fetch: after an answer, /next can say
  // "being written" while still holding the question just answered. Only a
  // question the server is serving right now, in a run still open, is shown.
  const staleAnswered =
    currentQuestion.data !== undefined && currentQuestion.data.attempt_id === answeredAttemptId;
  const openQuestion =
    currentQuestion.isError || session.data?.ended_at || staleAnswered
      ? undefined
      : currentQuestion.data;

  const submitAnswer = async () => {
    if (!openQuestion || answer.trim().length === 0) return;
    // Capture before the mutation resolves: `answer` gets cleared for the
    // next question as soon as this succeeds, but the result card still
    // needs to know what was actually typed.
    const submitted = answer;
    try {
      const scored = await answerAttempt.mutateAsync({
        attemptId: openQuestion.attempt_id,
        body: { answer: submitted },
      });
      setResult(scored);
      setAnsweredAttemptId(scored.attempt_id);
      setAnsweredOrdinal(openQuestion.ordinal);
      setLastAnswer(submitted);
      setAnswer("");
    } catch {
      // Mutation state renders the error.
    }
  };

  // "Next question": keep the result up and fetch /next right away rather than
  // waiting on cache staleness. The effect below swaps the result out.
  const advance = () => {
    setAdvancing(true);
    setAnswer("");
    void currentQuestion.refetch();
  };

  // Leave the result once /next has settled on anything but "still being
  // written": a fresh question, or a state the page renders in its place
  // (bank empty, curriculum done, a real error).
  const nextGenerating = unavailable?.code === "question_generating";
  const nextSettled =
    !currentQuestion.isFetching &&
    (currentQuestion.isError
      ? !nextGenerating
      : currentQuestion.data !== undefined && !staleAnswered);
  useEffect(() => {
    if (advancing && nextSettled) {
      setResult(null);
      setAdvancing(false);
    }
  }, [advancing, nextSettled]);

  // The tutorial column follows the loop: pre-teaching while a question is
  // open, the result card's blocks once it is answered.
  const tutorialBlocks = result
    ? (result.tutorial_blocks ?? [])
    : (openQuestion?.preteach_blocks ?? []);
  const hasTutorial = tutorialBlocks.length > 0 && !session.data?.ended_at;
  const tutorialPanel = hasTutorial ? (
    <div className="min-w-0 rounded-[1.25rem] border border-border/70 bg-white/86 px-5 py-5 shadow-[0_18px_40px_-34px_rgb(19_26_28_/_0.28)] sm:px-6 xl:col-start-1 xl:row-span-2 xl:row-start-2">
      <StudentTutorialBlocks blocks={tutorialBlocks} moment={result ? "after" : "before"} />
    </div>
  ) : null;
  // With no tutorial the question gets the full width and splits into a
  // problem pane and an answer pane, so the prompt keeps a readable measure.
  const rightColumn = hasTutorial ? "xl:col-start-2" : "xl:col-span-2";
  const splitQuestion = !hasTutorial;

  // A focused run (Learn on one topic, ADR-085) returns to the classroom to pick the next one.
  const focused = session.data?.focus_topic_id != null;
  // A study participant's run returns to the study's practice picker, and to the study steps
  // when an auto run ends, never to the join form or the professor console.
  const studyCourseId = studyCourseForStudent(session.data?.student_id);
  // In header mode a study participant's brand leads to the student home, not the join form.
  const headerMode = useIsHeaderMode();
  const studyBrand =
    headerMode && studyCourseId !== null
      ? { title: "Learning Study", href: "/students", productName: false }
      : {};
  const lobbyHref = `/students/join?set=${session.data?.set_version_id ?? ""}${
    studyCourseId !== null ? `&study=${studyCourseId}` : ""
  }` as Route;
  const doneHref = (
    studyCourseId !== null ? `/students/study/${studyCourseId}` : "/courses"
  ) as Route;
  const focusDone =
    focused && (session.data?.ended_at != null || unavailable?.code === "focus_completed");
  const questionLimit = session.data?.question_limit ?? null;
  // The result on screen answered the run's last question: it leads to the summary.
  const lastResult =
    result !== null &&
    (focusDone || (questionLimit !== null && (answeredOrdinal ?? 0) >= questionLimit));

  const practiceAgain = async () => {
    if (!session.data || session.data.focus_topic_id == null) return;
    try {
      const fresh = await startTrainingSession.mutateAsync({
        student_id: session.data.student_id,
        set_version_id: session.data.set_version_id ?? 0,
        focus_topic_id: session.data.focus_topic_id,
      });
      router.push(`/students/join/session/${fresh.id}` as Route);
    } catch {
      // Mutation state renders the backend error.
    }
  };

  // The server ended a focused run when it reached its limit; pick that up so polling stops.
  const focusCompleted = unavailable?.code === "focus_completed";
  const refetchSession = session.refetch;
  useEffect(() => {
    if (focusCompleted) void refetchSession();
  }, [focusCompleted, refetchSession]);

  const endRun = async () => {
    try {
      await endTrainingSession.mutateAsync(trainingSessionId);
      router.push(focused ? lobbyHref : doneHref);
    } catch {
      // Mutation state renders the backend error.
    }
  };

  return (
    <>
      {session.data ? null : <StudentBrand className="mb-0" />}
      {session.isPending ? <TableSkeleton rows={4} /> : null}
      {session.isError ? <QueryError error={session.error} /> : null}

      {session.data ? (
        // At xl+ the run header spans the top, the tutorial takes the wide
        // middle column and the question flow, then progress, sits on the
        // right. With no tutorial to show, the question flow is centred alone.
        // Below xl everything stacks in DOM order, which follows the loop:
        // pre-teaching above the question, but the verdict above the tutorial
        // it unlocked. Order is by DOM, not CSS `order`, so focus and screen
        // readers follow what is on screen.
        <div className="grid w-full gap-5 pb-8 xl:grid-cols-[minmax(0,1fr)_minmax(26rem,32rem)] xl:grid-rows-[auto_auto_1fr] xl:items-start">
          <PastQuestionSheet
            showSubtopics={!focused}
            attempt={selectedPastAttempt}
            detail={selectedPastQuestion.data ?? null}
            isOpen={selectedPastAttempt !== null}
            onOpenChange={(open) => {
              if (!open) {
                setSelectedPastAttempt(null);
              }
            }}
            onPrev={() => stepPastAttempt(-1)}
            onNext={() => stepPastAttempt(1)}
            hasPrev={selectedPastIndex > 0}
            hasNext={selectedPastIndex >= 0 && selectedPastIndex < sessionAttempts.length - 1}
          />

          {/* Brand on the left, run progress on the right. */}
          <div className="flex min-w-0 flex-col gap-5 md:flex-row md:items-stretch xl:col-span-2 xl:row-start-1">
            <StudentBrand className="mb-0 shrink-0" {...studyBrand} />
            <section className="min-w-0 flex-1 rounded-[1.25rem] border border-border/70 bg-white/86 px-5 py-5 shadow-[0_18px_40px_-34px_rgb(19_26_28_/_0.28)] sm:px-6">
              <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
                <div className="min-w-0 flex-1 space-y-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="outline" className="rounded-full bg-background px-2.5 py-0.5">
                      Run #{session.data.id}
                    </Badge>
                    {session.data.focus_topic_name ? (
                      <Badge className="gap-1 rounded-full bg-primary/10 px-2.5 py-0.5 text-primary hover:bg-primary/10">
                        <Target className="size-3.5" />
                        Learning: {session.data.focus_topic_name}
                      </Badge>
                    ) : (
                      <Badge variant="outline" className="rounded-full bg-background px-2.5 py-0.5">
                        Auto mode
                      </Badge>
                    )}
                    {currentStreak >= 2 ? (
                      <Badge className="gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-amber-900 hover:bg-amber-100">
                        <Flame className="size-3.5" />
                        {currentStreak} in a row
                      </Badge>
                    ) : null}
                    <span className="text-muted-foreground text-sm">
                      Started {learnerDate(session.data.created_at)}
                    </span>
                  </div>

                  <div className="grid gap-4 md:grid-cols-[minmax(0,18rem)_minmax(0,1fr)] md:items-end">
                    <div className="space-y-1">
                      <div className="font-medium text-muted-foreground text-sm">
                        {session.data.student_name
                          ? `${session.data.student_name} — progress`
                          : "Session progress"}
                      </div>
                      <div className="flex items-baseline gap-6">
                        <div className="font-heading font-semibold text-4xl text-foreground tracking-[-0.03em]">
                          {session.data.answered_count}
                          <span className="ml-2 font-medium font-sans text-base text-muted-foreground">
                            solved
                          </span>
                        </div>
                        {progress.data?.average_score != null ? (
                          <div className="font-heading font-semibold text-4xl text-foreground tracking-[-0.03em]">
                            {progress.data.average_score.toFixed(0)}
                            <span className="ml-2 font-medium font-sans text-base text-muted-foreground">
                              avg /100
                            </span>
                          </div>
                        ) : null}
                      </div>
                    </div>

                    <div className="space-y-2.5">
                      <div className="font-medium text-foreground text-sm">
                        {session.data.set_label ?? `Set #${session.data.set_version_id ?? "?"}`}
                      </div>
                      {session.data.question_limit ? (
                        <div className="space-y-1.5">
                          <div className="flex justify-between text-muted-foreground text-xs">
                            <span>
                              Question{" "}
                              {Math.min(
                                session.data.answered_count + 1,
                                session.data.question_limit,
                              )}{" "}
                              of {session.data.question_limit}
                            </span>
                            <span>{session.data.answered_count} solved</span>
                          </div>
                          <Progress
                            value={
                              (session.data.answered_count / session.data.question_limit) * 100
                            }
                            className="h-1.5"
                          />
                        </div>
                      ) : (
                        <div className="flex flex-wrap items-center gap-4 text-muted-foreground text-xs">
                          <span>{session.data.served_count} served total</span>
                          <span>{session.data.answered_count} solved</span>
                        </div>
                      )}
                      <QuestionTrail attempts={sessionAttempts} onSelect={setSelectedPastAttempt} />
                    </div>
                  </div>
                </div>
                {session.data.ended_at === null ? (
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => void endRun()}
                    disabled={endTrainingSession.isPending}
                    className="rounded-full bg-white px-4 lg:self-start"
                  >
                    End session
                  </Button>
                ) : null}
              </div>
              {progress.data ? <RunMastery progress={progress.data} /> : null}
            </section>
          </div>

          {result ? null : tutorialPanel}

          {/* Question column: alerts, the result, then the live question. */}
          <div className={`flex min-w-0 flex-col gap-5 xl:row-start-2 ${rightColumn}`}>
            {/* Only while /next is polled: with the result up and the query
                paused, a "generating" error is stale and would never clear. */}
            {nextGenerating && (result === null || advancing) && !session.data.ended_at ? (
              <GeneratingBanner title={unavailable?.message ?? "Writing your next question"} />
            ) : null}
            {endTrainingSession.isError ? <QueryError error={endTrainingSession.error} /> : null}

            {focusDone && result === null ? (
              <RunSummary
                topicName={session.data.focus_topic_name ?? "This topic"}
                attempts={sessionAttempts}
                questionLimit={questionLimit ?? sessionAttempts.length}
                onSelect={setSelectedPastAttempt}
                onPracticeAgain={() => void practiceAgain()}
                practicing={startTrainingSession.isPending}
                practiceError={startTrainingSession.isError ? startTrainingSession.error : null}
                lobbyHref={lobbyHref}
              />
            ) : null}

            {session.data.ended_at && !focused ? (
              <Alert className="border-emerald-500/25 bg-white/80 shadow-[0_20px_44px_-34px_rgb(19_26_28_/_0.32)]">
                <CheckCircle2 />
                <AlertTitle>Session closed</AlertTitle>
                <AlertDescription>
                  This run ended on {learnerDate(session.data.ended_at)}.{" "}
                  {studyCourseId !== null ? (
                    <Link href={doneHref}>Return to the study steps</Link>
                  ) : (
                    <Link href="/courses">Return to the students page</Link>
                  )}
                  .
                </AlertDescription>
              </Alert>
            ) : null}

            {result ? (
              <ResultCard
                result={result}
                detail={answeredQuestion.data ?? null}
                submittedAnswer={lastAnswer}
                onNext={lastResult ? () => setResult(null) : advance}
                advancing={advancing}
                last={lastResult}
              />
            ) : null}
            {answerAttempt.isError ? <QueryError error={answerAttempt.error} /> : null}

            {unavailable && !nextGenerating && !focusDone ? (
              <Alert>
                <AlertCircle />
                <AlertTitle>
                  {unavailable.code === "curriculum_completed"
                    ? "Syllabus completed"
                    : "Waiting for more questions"}
                </AlertTitle>
                <AlertDescription>
                  <p>{unavailable.message}</p>
                  {unavailable.detail ? <p>{unavailable.detail}</p> : null}
                  {unavailable.code === "no_question_available" ? (
                    <div className="space-y-2">
                      <p>This page checks for approved questions automatically.</p>
                      <div className="flex flex-wrap gap-2">
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={currentQuestion.isFetching}
                          onClick={() => void currentQuestion.refetch()}
                        >
                          Check again
                        </Button>
                        <Button
                          size="sm"
                          disabled={requestLiveQuestion.isPending}
                          onClick={() => requestLiveQuestion.mutate(trainingSessionId)}
                        >
                          <Sparkles />
                          Make me a new question
                        </Button>
                      </div>
                    </div>
                  ) : null}
                </AlertDescription>
              </Alert>
            ) : null}

            {(currentQuestion.isPending || staleAnswered) &&
            result === null &&
            !nextGenerating &&
            !session.data.ended_at ? (
              <TableSkeleton rows={3} />
            ) : null}
            {currentQuestion.isError && unavailable === null ? (
              <QueryError error={currentQuestion.error} />
            ) : null}

            {openQuestion && result === null ? (
              <Card className="overflow-hidden rounded-[2rem] border border-white/70 bg-[linear-gradient(180deg,rgba(255,255,255,0.98),rgba(247,250,249,0.92))] shadow-[0_30px_80px_-48px_rgb(19_26_28_/_0.45)]">
                <CardHeader className="gap-4 border-border/60 border-b px-6 py-6 sm:px-7">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <CardTitle className="text-[1.9rem] leading-none tracking-[-0.03em]">
                      Question {openQuestion.ordinal}
                    </CardTitle>
                    <Badge variant="outline" className="rounded-full bg-background/80 px-3 py-1">
                      {openQuestion.served_difficulty}
                    </Badge>
                    {openQuestion.question_type || openQuestion.response_type ? (
                      <Badge variant="outline" className="rounded-full bg-background/80 px-3 py-1">
                        {questionUI(openQuestion)?.label ??
                          questionTypeLabel(openQuestion.question_type)}
                      </Badge>
                    ) : null}
                    {openQuestion.resumed ? (
                      <Badge
                        variant="outline"
                        className="rounded-full bg-amber-50 px-3 py-1 text-amber-900"
                      >
                        Resumed
                      </Badge>
                    ) : null}
                  </div>
                  {/* A topic run (ADR-085) names its topic; the subtopic stays the engine's choice. */}
                  {session.data.focus_topic_name || openQuestion.subtopic_name ? (
                    <div className="wrap-anywhere font-medium text-muted-foreground text-sm">
                      {session.data.focus_topic_name ?? openQuestion.subtopic_name}
                    </div>
                  ) : null}
                </CardHeader>
                <CardContent
                  className={cn(
                    "space-y-5 px-6 py-6 sm:px-7",
                    splitQuestion &&
                      "xl:grid xl:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] xl:items-start xl:gap-8 xl:space-y-0",
                  )}
                >
                  <div className="min-w-0 space-y-4">
                    <div className="rounded-[1.5rem] border border-border/70 bg-white/80 p-5 shadow-[0_18px_40px_-34px_rgb(19_26_28_/_0.32)]">
                      <div className="mb-3 flex items-center justify-between gap-3">
                        <div className="font-medium text-[11px] text-muted-foreground uppercase tracking-[0.18em]">
                          Prompt
                        </div>
                        <ArrowUpRight className="size-4 text-muted-foreground" />
                      </div>
                      <QuestionBody
                        prompt={openQuestion.prompt}
                        stimulus={promptStimulus(openQuestion)}
                        figure={openQuestion.figure}
                        promptClassName="wrap-anywhere text-[0.98rem] leading-8"
                      />
                    </div>

                    {openQuestion.code ? <QuestionCode code={openQuestion.code} /> : null}
                  </div>

                  <div className="min-w-0">
                    <AnswerForm
                      question={openQuestion}
                      answer={answer}
                      onAnswerChange={setAnswer}
                      onSubmit={() => void submitAnswer()}
                      submitting={answerAttempt.isPending}
                    />
                  </div>
                </CardContent>
              </Card>
            ) : null}
          </div>

          {result ? tutorialPanel : null}
        </div>
      ) : null}
    </>
  );
}

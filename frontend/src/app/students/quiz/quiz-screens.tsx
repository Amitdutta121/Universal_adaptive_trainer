"use client";

/**
 * The student quiz link (ADR-084): `/students/quiz/{courseId}` lists a course's published
 * quizzes, `/{quizId}` shows the quiz's topics with the student's scores so far, and
 * `/{quizId}/learn/{topicId}` asks all of that topic's questions together, in order, with fixed
 * feedback (`?mode=review` replays a finished topic's answers). Subtopics are never shown. Answers are marked by the
 * server; what this browser answered is remembered in `quiz-progress.ts`.
 */

import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  BookOpenCheck,
  ChevronRight,
  CircleCheck,
  CircleX,
  Eye,
  Play,
  RotateCcw,
} from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { PromptText } from "@/components/prompt-text";
import { PythonCodeView } from "@/components/python-code";
import { EmptyState, QueryError, TableSkeleton } from "@/components/query-state";
import { QuestionBody } from "@/components/question-body";
import { QuestionCode } from "@/components/question-code";
import { promptStimulus } from "@/components/stimulus/as-stimulus";
import { StudentBrand } from "@/components/student-brand";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Progress } from "@/components/ui/progress";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { readApiError } from "@/lib/api/client";
import {
  runQuizCode,
  useAnswerQuizQuestion,
  useStudentQuiz,
  useStudentQuizList,
  useStudentQuizTopic,
} from "@/lib/api/quizzes";
import type { Schemas } from "@/lib/api/types";
import { questionTypeLabel, questionUI, type StudentQuestion } from "@/lib/question-types/registry";
import { CodeAnswerInput } from "@/lib/question-types/text-answer";
import { cn } from "@/lib/utils";
import { isStudyQuiz, marksHidden, studyPhase } from "../study/study-config";
import {
  clearQuizProgress,
  correctCount,
  isLevel,
  LEVELS,
  type Level,
  type QuizProgress,
  type StoredAnswer,
  summarise,
  type TopicProgress,
  useLevelPreference,
  useLevelProgress,
  useQuizLevel,
  useQuizProgress,
} from "./quiz-progress";

const CARD =
  "rounded-[1.35rem] border-border/70 bg-white/80 shadow-[0_18px_40px_-34px_rgb(19_26_28_/_0.3)] backdrop-blur-sm";
/** The adaptive session's question card (`student-session-screen.tsx`), so both read the same. */
const QUESTION_CARD =
  "overflow-hidden rounded-[2rem] border border-white/70 bg-[linear-gradient(180deg,rgba(255,255,255,0.98),rgba(247,250,249,0.92))] shadow-[0_30px_80px_-48px_rgb(19_26_28_/_0.45)]";

type QuizQuestionView = Schemas["StudentQuizQuestionOut"];
type QuizTopicView = Schemas["QuizTopicOut"];

// -- Levels (ADR-093): a levelled quiz is answered at one difficulty, switchable per question ----

const LEVEL_LABEL: Record<Level, string> = { easy: "Easy", medium: "Medium", hard: "Hard" };

/** One slot of a topic: the question id at each level it has. */
type Slot = Partial<Record<Level, number>>;

/** The questions to ask: on a levelled quiz, the chosen level's; otherwise all, in order. */
function servedQuestions(
  questions: QuizQuestionView[],
  slots: Slot[],
  level: Level,
): QuizQuestionView[] {
  if (!slots.length) return questions;
  const byId = new Map(questions.map((q) => [q.id, q]));
  return slots
    .map((slot) => (slot[level] === undefined ? undefined : byId.get(slot[level] as number)))
    .filter((q): q is QuizQuestionView => q !== undefined);
}

function levelCount(topic: QuizTopicView, level: Level): number {
  return topic.subtopics.reduce(
    (sum, sub) => sum + ((sub.difficulty_counts as Partial<Record<Level, number>>)?.[level] ?? 0),
    0,
  );
}

/** Topics with `question_count` as the student will answer them at `level`. */
function topicsAtLevel(topics: QuizTopicView[], levelled: boolean, level: Level) {
  if (!levelled) return topics;
  return topics.map((topic) => ({ ...topic, question_count: levelCount(topic, level) }));
}

const LEVEL_TONE: Record<Level, { bar: string; ring: string; text: string }> = {
  easy: { bar: "bg-emerald-500", ring: "hover:border-emerald-500/50", text: "text-emerald-800" },
  medium: { bar: "bg-amber-500", ring: "hover:border-amber-500/50", text: "text-amber-900" },
  hard: { bar: "bg-rose-500", ring: "hover:border-rose-500/50", text: "text-rose-800" },
};

/** One to three filled bars: how hard the level is, at a glance. */
function LevelMeter({ level }: { level: Level }) {
  const filled = LEVELS.indexOf(level) + 1;
  return (
    <span className="inline-flex items-end gap-0.5" aria-hidden>
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className={cn(
            "w-1.5 rounded-sm",
            ["h-2", "h-3", "h-4"][i],
            i < filled ? LEVEL_TONE[level].bar : "bg-border",
          )}
        />
      ))}
    </span>
  );
}

function LevelCard({
  level,
  total,
  entry,
  href,
  canRetake,
  showMarks,
  onPick,
}: {
  level: Level;
  total: number;
  entry: TopicProgress | undefined;
  href: (mode?: string) => Route;
  canRetake: boolean;
  showMarks: boolean;
  onPick: () => void;
}) {
  const answered = entry ? Object.keys(entry.answers).length : 0;
  const correct = correctCount(entry);
  const done = Boolean(entry?.completed);
  const tone = LEVEL_TONE[level];
  return (
    <div
      className={cn(
        "flex flex-col gap-4 rounded-[1.25rem] border border-border/70 bg-white p-5 transition-colors",
        tone.ring,
      )}
    >
      <div className="flex items-center justify-between gap-3">
        <span className="font-heading font-semibold text-lg tracking-[-0.02em]">
          {LEVEL_LABEL[level]}
        </span>
        <LevelMeter level={level} />
      </div>
      <div className="space-y-2">
        <div className="flex items-baseline justify-between text-sm">
          <span className="text-muted-foreground">{count(total, "question")}</span>
          {answered && showMarks ? (
            <span className={cn("font-medium", tone.text)}>{percent(correct, answered)}%</span>
          ) : null}
        </div>
        <Progress value={percent(answered, total)} className="h-1.5" />
        <div className="text-muted-foreground text-xs">
          {done
            ? showMarks
              ? `Completed · ${correct}/${total} correct`
              : "Completed"
            : answered
              ? `${answered} of ${total} answered`
              : "Not started"}
        </div>
      </div>
      <div className="mt-auto flex gap-1.5">
        {done && !showMarks ? null : done ? (
          <>
            <Button asChild size="sm" variant="outline" className="flex-1 rounded-full">
              <Link href={href("review")} onClick={onPick}>
                <Eye />
                Review
              </Link>
            </Button>
            {canRetake ? (
              <RetakeButton
                href={href("retake")}
                onPick={onPick}
                iconOnly
                size="sm"
                className="rounded-full px-3"
              />
            ) : null}
          </>
        ) : (
          <Button asChild size="sm" className="flex-1 rounded-full" disabled={!total}>
            <Link href={href()} onClick={onPick}>
              {answered ? <Play /> : null}
              {answered ? "Continue" : "Start"}
              {answered ? null : <ArrowRight />}
            </Link>
          </Button>
        )}
      </div>
    </div>
  );
}

/** Learn on a levelled quiz: pick the topic's difficulty, with this browser's progress in each. */
function LevelDialog({
  topic,
  levelProgress,
  href,
  canRetake,
  showMarks,
  onPick,
  onClose,
}: {
  topic: QuizTopicView | null;
  levelProgress: Record<Level, QuizProgress>;
  href: (topicId: number, level: Level, mode?: string) => Route;
  canRetake: boolean;
  showMarks: boolean;
  onPick: (level: Level) => void;
  onClose: () => void;
}) {
  return (
    <Dialog open={topic !== null} onOpenChange={(open) => (open ? null : onClose())}>
      <DialogContent className="max-w-[calc(100%-2rem)] rounded-[1.5rem] sm:max-w-2xl">
        {topic ? (
          <>
            <DialogHeader>
              <DialogTitle className="font-heading text-2xl tracking-[-0.03em]">
                {topic.name}
              </DialogTitle>
              <DialogDescription>Choose a difficulty</DialogDescription>
            </DialogHeader>
            <div className="grid gap-3 sm:grid-cols-3">
              {LEVELS.map((level) => (
                <LevelCard
                  key={level}
                  level={level}
                  total={levelCount(topic, level)}
                  entry={levelProgress[level][topic.id]}
                  href={(mode) => href(topic.id, level, mode)}
                  canRetake={canRetake}
                  showMarks={showMarks}
                  onPick={() => onPick(level)}
                />
              ))}
            </div>
          </>
        ) : null}
      </DialogContent>
    </Dialog>
  );
}

/** Asks before something that clears answers. */
function ConfirmDialog({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel,
  onConfirm,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description: string;
  confirmLabel: string;
  onConfirm: () => void;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button variant="destructive" onClick={onConfirm}>
            {confirmLabel}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

/** Retake a finished topic: clears its answers, so it asks first. */
function RetakeButton({
  href,
  onPick,
  iconOnly = false,
  size,
  variant = "ghost",
  className,
}: {
  href: Route;
  onPick?: () => void;
  iconOnly?: boolean;
  size?: "sm";
  variant?: "ghost" | "outline";
  className?: string;
}) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button
        size={size}
        variant={variant}
        className={className}
        aria-label={iconOnly ? "Retake" : undefined}
        onClick={() => setOpen(true)}
      >
        <RotateCcw />
        {iconOnly ? null : "Retake"}
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={setOpen}
        title="Retake this topic?"
        description="Your answers to this topic will be cleared."
        confirmLabel="Retake"
        onConfirm={() => {
          setOpen(false);
          onPick?.();
          router.push(href);
        }}
      />
    </>
  );
}

/** The quiz-wide difficulty: ask on each Learn, or always use one level. */
function LevelPreferencePicker({
  value,
  onChange,
}: {
  value: Level | null;
  onChange: (level: Level | null) => void;
}) {
  const options: { id: Level | null; label: string }[] = [
    { id: null, label: "Ask each time" },
    ...LEVELS.map((level) => ({ id: level, label: LEVEL_LABEL[level] })),
  ];
  return (
    <fieldset
      aria-label="Difficulty"
      className="inline-flex flex-wrap rounded-full border border-border/70 bg-white p-0.5"
    >
      {options.map((option) => (
        <button
          key={option.id ?? "ask"}
          type="button"
          aria-pressed={value === option.id}
          onClick={() => onChange(option.id)}
          className={cn(
            "inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 font-medium text-sm transition-colors",
            value === option.id
              ? "bg-primary text-primary-foreground"
              : "text-muted-foreground hover:text-foreground",
          )}
        >
          {option.id ? <LevelMeter level={option.id} /> : null}
          {option.label}
        </button>
      ))}
    </fieldset>
  );
}

/** A levelled topic's row: each level the student has started, with its score so far. */
function LevelledTopicStatus({
  topic,
  levelProgress,
}: {
  topic: QuizTopicView;
  levelProgress: Record<Level, QuizProgress>;
}) {
  const started = LEVELS.filter((level) => levelProgress[level][topic.id]);
  if (!started.length) return <>{count(topic.question_count, "question")} · 3 levels</>;
  return (
    <span className="inline-flex flex-wrap items-center gap-x-3 gap-y-1">
      {started.map((level) => {
        const entry = levelProgress[level][topic.id];
        const answered = entry ? Object.keys(entry.answers).length : 0;
        return (
          <span key={level} className="inline-flex items-center gap-1.5">
            <LevelMeter level={level} />
            {LEVEL_LABEL[level]}{" "}
            {entry?.completed ? "✓" : `${answered}/${levelCount(topic, level)}`}
          </span>
        );
      })}
    </span>
  );
}

function count(n: number, word: string) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

function percent(correct: number, total: number) {
  return total ? Math.round((correct / total) * 100) : 0;
}

function scoreTone(value: number) {
  return value >= 80
    ? "bg-emerald-600/10 text-emerald-800"
    : value >= 50
      ? "bg-amber-500/12 text-amber-900"
      : "bg-rose-500/10 text-rose-800";
}

function learnHref(
  courseId: number,
  quizId: number,
  topicId: number,
  mode?: string,
  level?: Level | null,
) {
  const base = `/students/quiz/${courseId}/${quizId}/learn/${topicId}`;
  const query = new URLSearchParams();
  if (mode) query.set("mode", mode);
  if (level) query.set("level", level);
  const search = query.toString();
  return (search ? `${base}?${search}` : base) as Route;
}

/** Auto mode: the topic's questions, then straight on to the next unfinished topic. */
function autoHref(courseId: number, quizId: number, topicId: number, level?: Level | null) {
  const levelPart = level ? `&level=${level}` : "";
  return `/students/quiz/${courseId}/${quizId}/learn/${topicId}?auto=1${levelPart}` as Route;
}

/** The first topic with questions that is not finished, after `afterId` when given. */
function nextOpenTopic<T extends { id: number; question_count: number }>(
  topics: readonly T[],
  progress: Record<number, TopicProgress | undefined>,
  afterId?: number,
) {
  const start = afterId === undefined ? 0 : topics.findIndex((t) => t.id === afterId) + 1;
  return topics.slice(start).find((t) => t.question_count > 0 && !progress[t.id]?.completed);
}

function NotAvailable({ error }: { error: unknown }) {
  if (readApiError(error)?.status === 404) {
    return (
      <EmptyState
        title="This quiz link is not available"
        hint="Ask your instructor for the current link."
      />
    );
  }
  return <QueryError error={error} />;
}

function BackLink({ href, label }: { href: string; label: string }) {
  return (
    <Link
      href={href as Route}
      className="inline-flex w-fit items-center gap-1.5 text-[rgb(45_68_66)] text-sm hover:text-foreground"
    >
      <ArrowLeft className="size-4" />
      {label}
    </Link>
  );
}

// -- Course quiz list ------------------------------------------------------------------------

function QuizCardProgress({ quizId }: { quizId: number }) {
  const { progress, loaded } = useQuizProgress(quizId);
  const summary = summarise(progress);
  if (!loaded || summary.average === null) return null;
  return (
    <span
      className={cn("rounded-full px-2.5 py-1 font-medium text-xs", scoreTone(summary.average))}
    >
      {summary.average}% average
    </span>
  );
}

export function StudentQuizListScreen({ courseId }: { courseId: number }) {
  const list = useStudentQuizList(courseId);
  if (list.isPending) return <TableSkeleton rows={3} />;
  if (list.isError) return <NotAvailable error={list.error} />;
  const { course_name: courseName, quizzes } = list.data;

  return (
    <div className="mx-auto w-full max-w-3xl space-y-5">
      <div className="space-y-1">
        <p className="student-shell__eyebrow">{courseName}</p>
        <h1 className="font-heading font-semibold text-3xl tracking-[-0.03em]">Quizzes</h1>
      </div>

      {quizzes.length === 0 ? (
        <EmptyState title="No quizzes yet" hint="Your instructor has not published a quiz." />
      ) : (
        <ul className="space-y-3">
          {quizzes.map((quiz) => (
            <li key={quiz.id}>
              <Link
                href={`/students/quiz/${courseId}/${quiz.id}` as Route}
                className={cn(
                  CARD,
                  "group flex items-center gap-4 border p-5 transition-colors hover:border-primary/40 hover:bg-white",
                )}
              >
                <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
                  <BookOpenCheck className="size-5" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block font-heading font-semibold text-lg leading-tight">
                    {quiz.title}
                  </span>
                  {quiz.description ? (
                    <span className="mt-1 block text-muted-foreground text-sm">
                      {quiz.description}
                    </span>
                  ) : null}
                  <span className="mt-2 block text-[rgb(63_90_88)] text-xs">
                    {count(quiz.topic_count, "topic")} · {count(quiz.question_count, "question")}
                  </span>
                </span>
                {marksHidden(courseId, quiz.id) ? null : <QuizCardProgress quizId={quiz.id} />}
                <ChevronRight className="size-5 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5" />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

// -- One quiz: progress and topics -----------------------------------------------------

function ProgressSummary({
  completed,
  available,
  correct,
  answered,
  average,
  showMarks,
}: {
  completed: number;
  available: number;
  correct: number;
  answered: number;
  average: number | null;
  showMarks: boolean;
}) {
  return (
    <Card className={CARD}>
      <CardContent
        className={cn("grid gap-5 py-1 sm:items-center", showMarks && "sm:grid-cols-[auto_1fr]")}
      >
        {showMarks ? (
          <div className="space-y-0.5 sm:border-border/60 sm:border-r sm:pr-6">
            <div className="text-muted-foreground text-xs uppercase tracking-[0.14em]">
              Average score
            </div>
            <div className="font-heading font-semibold text-4xl tracking-[-0.03em]">
              {average === null ? "—" : `${average}%`}
            </div>
          </div>
        ) : null}
        <div className="space-y-2">
          <div className="flex flex-wrap justify-between gap-x-4 gap-y-1 text-sm">
            <span>
              <strong className="font-semibold">{completed}</strong>
              <span className="text-muted-foreground"> of {available} topics completed</span>
            </span>
            {showMarks ? (
              <span className="text-muted-foreground">
                {correct} of {answered} questions correct
              </span>
            ) : null}
          </div>
          <Progress value={percent(completed, available)} className="h-2" />
        </div>
      </CardContent>
    </Card>
  );
}

function TopicActions({
  entry,
  hasQuestions,
  href,
  canRetake,
  showMarks,
}: {
  entry: TopicProgress | undefined;
  hasQuestions: boolean;
  href: (mode?: string) => Route;
  /** False on a study quiz, where each question is answered once (ADR-091). */
  canRetake: boolean;
  /** False on the study's pre-test and post-test: there is nothing to review (ADR-106). */
  showMarks: boolean;
}) {
  if (entry?.completed && !showMarks) return null;
  if (!hasQuestions) {
    return (
      <Button size="sm" variant="outline" className="rounded-full px-4" disabled>
        Learn
      </Button>
    );
  }
  if (entry?.completed) {
    return (
      <div className="flex gap-1.5">
        <Button asChild size="sm" variant="outline" className="rounded-full px-3">
          <Link href={href("review")}>
            <Eye />
            Review
          </Link>
        </Button>
        {canRetake ? (
          <RetakeButton href={href("retake")} size="sm" className="rounded-full px-3" />
        ) : null}
      </div>
    );
  }
  if (entry && Object.keys(entry.answers).length > 0) {
    return (
      <Button
        asChild
        size="sm"
        className="rounded-full bg-amber-500 px-4 text-amber-950 hover:bg-amber-500/85"
      >
        <Link href={href()}>
          <Play />
          Continue
        </Link>
      </Button>
    );
  }
  return (
    <Button asChild size="sm" className="rounded-full px-4">
      <Link href={href()}>
        Learn
        <ArrowRight />
      </Link>
    </Button>
  );
}

function TopicStatus({
  entry,
  questionCount,
  showMarks,
}: {
  entry?: TopicProgress;
  questionCount: number;
  showMarks: boolean;
}) {
  if (!questionCount) return <>No questions yet</>;
  if (entry?.completed && !showMarks) return <>Completed</>;
  if (entry?.completed) {
    const correct = correctCount(entry);
    const value = percent(correct, entry.total);
    return (
      <span className="inline-flex items-center gap-2">
        <span className={cn("rounded-full px-2 py-0.5 font-medium", scoreTone(value))}>
          {correct}/{entry.total} · {value}%
        </span>
        Completed
      </span>
    );
  }
  const answered = entry ? Object.keys(entry.answers).length : 0;
  if (answered) return <>{`${answered} of ${questionCount} answered`}</>;
  return <>{count(questionCount, "question")}</>;
}

export function StudentQuizScreen({ courseId, quizId }: { courseId: number; quizId: number }) {
  const quiz = useStudentQuiz(quizId);
  const { level, setLevel } = useQuizLevel(quizId);
  const levelled = quiz.data?.levelled ?? false;
  const { progress, clear } = useQuizProgress(quizId, levelled ? level : null);
  const { levelProgress, reload } = useLevelProgress(quizId);
  const [confirmReset, setConfirmReset] = useState(false);
  const { preference, setPreference } = useLevelPreference(quizId);
  // The topic whose Learn opened the difficulty picker.
  const [picking, setPicking] = useState<QuizTopicView | null>(null);
  // A fixed difficulty skips the picker; auto mode runs at it too.
  const runLevel = preference ?? level;
  if (quiz.isPending) return <TableSkeleton rows={5} />;
  if (quiz.isError || quiz.data.course_id !== courseId) {
    return <NotAvailable error={quiz.error ?? { status: 404, code: "", message: "" }} />;
  }
  const data = quiz.data;
  const showMarks = !marksHidden(courseId, quizId);
  const topics = topicsAtLevel(data.topics, levelled, level);
  const available = topics.filter((topic) => topic.question_count);
  const summary = summarise(
    Object.fromEntries(available.filter((t) => progress[t.id]).map((t) => [t.id, progress[t.id]])),
  );
  const autoStart = nextOpenTopic(topics, progress);
  const started = levelled
    ? LEVELS.some((l) => Object.keys(levelProgress[l]).length)
    : Object.keys(progress).length > 0;
  const resetAll = () => {
    clearQuizProgress(quizId);
    clear();
    reload();
    setConfirmReset(false);
  };

  return (
    <div className="mx-auto w-full max-w-3xl space-y-5">
      {isStudyQuiz(courseId, quizId) ? (
        <BackLink href={`/students/study/${courseId}`} label="Study steps" />
      ) : (
        <BackLink href={`/students/quiz/${courseId}`} label="All quizzes" />
      )}
      <div className="space-y-2">
        <p className="student-shell__eyebrow">{data.course_name}</p>
        <h1 className="font-heading font-semibold text-3xl tracking-[-0.03em]">{data.title}</h1>
        {data.description ? (
          <p className="text-muted-foreground leading-6">{data.description}</p>
        ) : null}
      </div>

      <ProgressSummary {...summary} available={available.length} showMarks={showMarks} />

      {levelled || autoStart || started ? (
        <div className="flex flex-wrap items-center justify-between gap-3">
          {levelled ? (
            <div className="flex flex-wrap items-center gap-3">
              <span className="font-medium text-sm">Difficulty</span>
              <LevelPreferencePicker value={preference} onChange={setPreference} />
            </div>
          ) : (
            <span />
          )}
          <div className="flex flex-wrap items-center gap-2">
            {started ? (
              <Button
                variant="outline"
                className="rounded-full px-4"
                onClick={() => setConfirmReset(true)}
              >
                <RotateCcw />
                Reset
              </Button>
            ) : null}
            {autoStart ? (
              <Button asChild className="rounded-full px-5">
                <Link href={autoHref(courseId, quizId, autoStart.id, levelled ? runLevel : null)}>
                  <Play />
                  {summary.answered ? "Continue in auto mode" : "Start auto mode"}
                  {levelled ? <span className="opacity-75">· {LEVEL_LABEL[runLevel]}</span> : null}
                </Link>
              </Button>
            ) : null}
          </div>
        </div>
      ) : null}

      <ConfirmDialog
        open={confirmReset}
        onOpenChange={setConfirmReset}
        title="Reset this quiz?"
        description={
          levelled
            ? "Your answers at every difficulty will be cleared."
            : "Your answers will be cleared."
        }
        confirmLabel="Reset"
        onConfirm={resetAll}
      />

      <Card className={CARD}>
        <CardContent className="px-0 py-0">
          <ul className="divide-y divide-border/60">
            {topics.map((topic, index) => (
              <li key={topic.id} className="flex items-center gap-4 px-6 py-4">
                <span className="w-6 shrink-0 font-mono text-[rgb(63_90_88)] text-xs tabular-nums">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="font-medium">{topic.name}</div>
                  <div className="mt-0.5 text-muted-foreground text-xs">
                    {levelled ? (
                      <LevelledTopicStatus
                        topic={data.topics[index]}
                        levelProgress={levelProgress}
                      />
                    ) : (
                      <TopicStatus
                        entry={progress[topic.id]}
                        questionCount={topic.question_count}
                        showMarks={showMarks}
                      />
                    )}
                  </div>
                </div>
                {levelled && preference ? (
                  <TopicActions
                    entry={levelProgress[preference][topic.id]}
                    hasQuestions={levelCount(data.topics[index], preference) > 0}
                    href={(mode) => learnHref(courseId, quizId, topic.id, mode, preference)}
                    canRetake={studyPhase(courseId, quizId) === null}
                    showMarks={showMarks}
                  />
                ) : levelled ? (
                  <Button
                    size="sm"
                    className="rounded-full px-4"
                    disabled={!data.topics[index].question_count}
                    onClick={() => setPicking(data.topics[index])}
                  >
                    Learn
                    <ArrowRight />
                  </Button>
                ) : (
                  <TopicActions
                    entry={progress[topic.id]}
                    hasQuestions={topic.question_count > 0}
                    href={(mode) => learnHref(courseId, quizId, topic.id, mode)}
                    canRetake={studyPhase(courseId, quizId) === null}
                    showMarks={showMarks}
                  />
                )}
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>

      {levelled ? (
        <LevelDialog
          topic={picking}
          levelProgress={levelProgress}
          href={(topicId, pickedLevel, mode) =>
            learnHref(courseId, quizId, topicId, mode, pickedLevel)
          }
          canRetake={studyPhase(courseId, quizId) === null}
          showMarks={showMarks}
          onPick={setLevel}
          onClose={() => setPicking(null)}
        />
      ) : null}
    </div>
  );
}

// -- Learn: one topic's questions together, in order ------------------------------------------------

/**
 * The adaptive classroom's multiple-choice input reads a served question; a quiz question has
 * only what that input uses (its options, and an id to key the radios by), so it is adapted
 * here rather than given an input of its own: students see one multiple-choice UI everywhere.
 */
/**
 * The quiz question in the shape the adaptive classroom's per-type inputs read (ADR-086), so a
 * quiz asks every question type with the same components. Quiz questions have no attempt; the
 * question id stands in for it (the inputs only key local state on it).
 */
function asServedQuestion(question: QuizQuestionView): StudentQuestion {
  return {
    ...question,
    attempt_id: question.id,
    question_id: question.id,
  } as unknown as StudentQuestion;
}

/** The question's type as students read it: its response for a blueprint question. */
function quizQuestionLabel(question: QuizQuestionView): string {
  return questionUI(question)?.label ?? questionTypeLabel(question.question_type);
}

function resultLabel(answer: StoredAnswer) {
  if (answer.correct) return "Correct";
  return answer.score > 0 ? `Partly right · ${Math.round(answer.score)}/100` : "Not quite";
}

/**
 * The mark and the static feedback every student gets for this question. The explanation is
 * held back (`showExplanation`) while a wrong code-completion answer can still be retried.
 */
function Feedback({
  answer,
  showExplanation = true,
}: {
  answer: StoredAnswer;
  showExplanation?: boolean;
}) {
  return (
    <div
      className={cn(
        "space-y-2 rounded-[1.15rem] border p-4",
        answer.correct
          ? "border-emerald-600/30 bg-emerald-50/70"
          : "border-rose-500/30 bg-rose-50/70",
      )}
    >
      <div className="flex flex-wrap items-center gap-2 font-medium text-sm">
        {answer.correct ? (
          <CircleCheck className="size-4 text-emerald-700" />
        ) : (
          <CircleX className="size-4 text-rose-600" />
        )}
        {resultLabel(answer)}
        {answer.total_tests ? (
          <span className="font-normal text-muted-foreground">
            · {answer.passed_tests} of {answer.total_tests} tests passed
          </span>
        ) : null}
        {answer.attempts && answer.attempts > 1 ? (
          <span className="font-normal text-muted-foreground">· attempt {answer.attempts}</span>
        ) : null}
      </div>
      {answer.detail && !answer.correct ? (
        <pre className="overflow-x-auto whitespace-pre-wrap text-foreground text-sm leading-6">
          {answer.detail}
        </pre>
      ) : null}
      {showExplanation && answer.explanation ? (
        <PromptText text={answer.explanation} className="text-sm leading-6" />
      ) : null}
    </div>
  );
}

/** The pre-test and post-test: the answer is kept, its mark is not shown (ADR-106). */
function AnswerRecorded() {
  return (
    <div className="flex items-center gap-2 rounded-[1.15rem] border border-border/70 bg-white p-4 font-medium text-sm">
      <CircleCheck className="size-4 text-muted-foreground" />
      Answer recorded
    </div>
  );
}

/** Wrong code-completion answers can be fixed and checked again, until the solution is shown. */
function canRetry(question: QuizQuestionView, answer: StoredAnswer): boolean {
  return !answer.correct && question.question_type === "code_completion";
}

/** What was correct, by the type's own review (the adaptive classroom's `AnswerReview`). */
function AnswerKey({ question, answer }: { question: QuizQuestionView; answer: StoredAnswer }) {
  const typeUI = questionUI({ ...question, content: answer.content });
  const reference = answer.content.reference_solution;
  return (
    <div className="space-y-4">
      {typeUI ? (
        <typeUI.ReviewContent content={answer.content} submittedAnswer={answer.answer} />
      ) : null}
      {typeUI?.showReferenceSolution && typeof reference === "string" && reference ? (
        <div className="space-y-2">
          <div className="font-medium text-foreground text-sm">Reference solution</div>
          <div className="overflow-hidden rounded-[1rem] border border-border/70 bg-slate-950">
            <PythonCodeView code={reference} />
          </div>
        </div>
      ) : null}
    </div>
  );
}

/** One question in the adaptive session's card: prompt on the left, the answer on the right. */
function QuestionCard({
  number,
  total,
  question,
  topicName,
  answering = false,
  children,
}: {
  number: number;
  total: number;
  question: QuizQuestionView;
  topicName: string;
  answering?: boolean;
  children: React.ReactNode;
}) {
  return (
    <Card className={QUESTION_CARD}>
      <CardHeader className="gap-3 border-border/60 border-b px-6 py-5 sm:px-7">
        <div className="flex flex-wrap items-center gap-2.5">
          <CardTitle className="text-[1.6rem] leading-none tracking-[-0.03em]">
            Question {number}
          </CardTitle>
          <Badge variant="outline" className="rounded-full bg-background/80 px-3 py-1">
            {number} of {total}
          </Badge>
          <Badge variant="outline" className="rounded-full bg-background/80 px-3 py-1">
            {quizQuestionLabel(question)}
          </Badge>
        </div>
        <div className="wrap-anywhere font-medium text-muted-foreground text-sm">{topicName}</div>
      </CardHeader>
      <CardContent className="space-y-5 px-6 py-6 sm:px-7 lg:grid lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:items-start lg:gap-8 lg:space-y-0">
        <div className="min-w-0 space-y-4">
          <div className="rounded-[1.5rem] border border-border/70 bg-white/80 p-5 shadow-[0_18px_40px_-34px_rgb(19_26_28_/_0.32)]">
            <div className="mb-3 flex items-center justify-between gap-3">
              <div className="font-medium text-[11px] text-muted-foreground uppercase tracking-[0.18em]">
                Prompt
              </div>
              <ArrowUpRight className="size-4 text-muted-foreground" />
            </div>
            <QuestionBody
              prompt={question.prompt}
              stimulus={answering ? promptStimulus(question) : question.stimulus}
              figure={question.figure as StudentQuestion["figure"]}
              promptClassName="wrap-anywhere text-[0.98rem] leading-8"
            />
          </div>
          {question.code ? <QuestionCode code={question.code} /> : null}
        </div>
        <div className="min-w-0 space-y-5">{children}</div>
      </CardContent>
    </Card>
  );
}

/**
 * This topic's questions so far as chips, coloured by result, as the adaptive session's
 * "Recent questions" strip; each opens the side panel. The current one is dashed.
 */
function QuizTrail({
  questions,
  answers,
  current,
  showMarks,
  onSelect,
}: {
  questions: QuizQuestionView[];
  answers: Record<string, StoredAnswer>;
  current: number;
  showMarks: boolean;
  onSelect: (index: number) => void;
}) {
  if (questions.length < 2 && !answers[questions[0]?.id ?? -1]) return null;
  return (
    <ol className="flex flex-wrap gap-1.5 pt-1" aria-label="Questions so far">
      {questions.map((question, index) => {
        const answer = answers[question.id];
        const state = !answer
          ? "current"
          : !showMarks
            ? "answered"
            : answer.correct
              ? "correct"
              : "wrong";
        const stateLabel = {
          current: "in progress",
          answered: "answered",
          correct: "correct",
          wrong: "incorrect",
        }[state];
        const label = `Q${index + 1} · ${stateLabel}`;
        return (
          <li key={question.id}>
            <button
              type="button"
              title={label}
              aria-label={label}
              onClick={() => onSelect(index)}
              className={cn(
                "h-7 min-w-9 rounded-md border px-2 font-medium text-xs tabular-nums transition-colors",
                state === "correct" &&
                  "border-emerald-500/30 bg-emerald-50 text-emerald-900 hover:bg-emerald-100",
                state === "wrong" &&
                  "border-rose-500/30 bg-rose-50 text-rose-900 hover:bg-rose-100",
                state === "answered" && "border-border bg-muted text-foreground",
                state === "current" &&
                  (index === current
                    ? "border-foreground/30 border-dashed bg-white text-foreground hover:bg-muted"
                    : "border-border bg-white text-muted-foreground hover:bg-muted"),
              )}
            >
              Q{index + 1}
            </button>
          </li>
        );
      })}
    </ol>
  );
}

/** An earlier question in a side panel, as the adaptive session's past-question panel. */
function QuizPastSheet({
  index,
  last,
  questions,
  answers,
  topicName,
  showMarks,
  onIndexChange,
}: {
  index: number | null;
  /** The highest position the panel may step to: the current question. */
  last: number;
  questions: QuizQuestionView[];
  answers: Record<string, StoredAnswer>;
  topicName: string;
  showMarks: boolean;
  onIndexChange: (index: number | null) => void;
}) {
  const question = index === null ? null : questions[index];
  const answer = question ? answers[question.id] : undefined;
  return (
    <Sheet open={question != null} onOpenChange={(open) => !open && onIndexChange(null)}>
      <SheetContent
        side="right"
        className="w-full max-w-2xl overflow-y-auto border-border border-l bg-background p-0 sm:max-w-2xl"
      >
        <SheetHeader className="border-border/70 border-b px-5 py-4">
          <SheetTitle>{index === null ? "Past question" : `Question ${index + 1}`}</SheetTitle>
          <SheetDescription>
            Review a past question, then close this panel to continue.
          </SheetDescription>
          <div className="flex items-center gap-2 pt-1">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={!index}
              onClick={() => index && onIndexChange(index - 1)}
            >
              <ArrowLeft />
              Previous
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={index === null || index >= last}
              onClick={() => index !== null && onIndexChange(index + 1)}
            >
              Next
              <ArrowRight />
            </Button>
          </div>
        </SheetHeader>

        {question ? (
          <div className="space-y-5 px-5 py-5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="outline">{quizQuestionLabel(question)}</Badge>
              {answer && !showMarks ? (
                <Badge variant="secondary">Answered</Badge>
              ) : (
                <Badge
                  variant={answer ? (answer.correct ? "secondary" : "destructive") : "outline"}
                >
                  {answer ? (answer.correct ? "Correct" : "Incorrect") : "Open"}
                </Badge>
              )}
            </div>
            <div className="space-y-2">
              <div className="font-medium text-foreground text-sm">{topicName}</div>
              <div className="wrap-anywhere rounded-[1rem] border border-border/70 bg-card/80 px-4 py-4 text-sm">
                <QuestionBody
                  prompt={question.prompt}
                  stimulus={question.stimulus}
                  figure={question.figure as StudentQuestion["figure"]}
                />
              </div>
              {question.code ? <QuestionCode code={question.code} /> : null}
            </div>
            {answer && !showMarks ? (
              <AnswerRecorded />
            ) : answer ? (
              <>
                <Feedback answer={answer} />
                <AnswerKey question={question} answer={answer} />
              </>
            ) : (
              <div className="rounded-[1rem] border border-amber-500/25 bg-amber-50 px-4 py-3 text-amber-900 text-sm">
                This question is still open, so its answer is hidden.
              </div>
            )}
          </div>
        ) : null}
      </SheetContent>
    </Sheet>
  );
}

export function StudentQuizLearnScreen({
  courseId,
  quizId,
  topicId,
  mode,
  level: levelParam,
  auto = false,
}: {
  courseId: number;
  quizId: number;
  topicId: number;
  /** `review` replays stored answers; `retake` clears them and starts over. */
  mode?: string;
  /** A levelled quiz's difficulty, as picked on Learn; else the last one chosen. */
  level?: string;
  /** Auto mode: the end of this topic leads straight into the next unfinished one. */
  auto?: boolean;
}) {
  const router = useRouter();
  const topic = useStudentQuizTopic(quizId, topicId);
  const quiz = useStudentQuiz(quizId);
  const answerQuestion = useAnswerQuizQuestion();
  const stored = useQuizLevel(quizId);
  const level: Level = isLevel(levelParam) ? levelParam : stored.level;
  const levelled = (topic.data?.slots?.length ?? 0) > 0;
  const { progress, loaded, recordAnswer, reset } = useQuizProgress(
    quizId,
    levelled ? level : null,
  );
  // A study quiz is answered once per question: no retake, no retry (ADR-091).
  const phase = studyPhase(courseId, quizId);
  const singleAnswer = phase !== null;
  const showMarks = !marksHidden(courseId, quizId);
  const [index, setIndex] = useState<number | null>(null);
  // The answer being written, as the type's AnswerInput produces it.
  const [draft, setDraft] = useState("");
  const [finished, setFinished] = useState(false);
  // A wrong code-completion answer reopened for another try, and whether its solution is shown
  // (once it is, the question can no longer be retried).
  const [retrying, setRetrying] = useState(false);
  const [revealed, setRevealed] = useState(false);
  // The earlier question open in the side panel, by position; `null` when it is closed.
  const [pastIndex, setPastIndex] = useState<number | null>(null);

  const questions = servedQuestions(
    topic.data?.questions ?? [],
    (topic.data?.slots ?? []) as Slot[],
    level,
  );
  const runLevel = levelled ? level : null;
  const total = questions.length;
  const entry = progress[topicId];
  const back = `/students/quiz/${courseId}/${quizId}`;
  const nextTopic = auto
    ? nextOpenTopic(topicsAtLevel(quiz.data?.topics ?? [], levelled, level), progress, topicId)
    : undefined;

  /** Auto mode's step after a topic: the next unfinished topic, or back to the quiz. */
  function continueAuto() {
    router.push(nextTopic ? autoHref(courseId, quizId, nextTopic.id, runLevel) : (back as Route));
  }

  // Start where this browser left off: a retake clears the topic, a finished one opens on
  // its score, and one in progress resumes at the first unanswered question.
  // biome-ignore lint/correctness/useExhaustiveDependencies: decide the starting point once
  useEffect(() => {
    if (!loaded || !topic.data || index !== null || (auto && !quiz.data)) return;
    if (mode === "retake" && !singleAnswer) {
      reset(topicId);
      router.replace(learnHref(courseId, quizId, topicId, undefined, runLevel));
      setIndex(0);
      return;
    }
    if (entry?.completed && mode !== "review") {
      if (auto) {
        continueAuto();
        return;
      }
      setFinished(true);
      setIndex(0);
      return;
    }
    const firstOpen = questions.findIndex((q) => !entry?.answers[q.id]);
    setIndex(firstOpen < 0 ? 0 : firstOpen);
  }, [loaded, topic.data, quiz.data, level]);

  // When the current question was put on screen, sent with its answer so a study quiz records
  // the time spent on each question (ADR-091).
  const currentQuestionId = index === null ? undefined : questions[index]?.id;
  const shownAt = useRef<number | null>(null);
  useEffect(() => {
    if (currentQuestionId !== undefined) shownAt.current = Date.now();
  }, [currentQuestionId]);

  if (topic.isPending || (index === null && !topic.isError)) {
    return <TableSkeleton rows={4} />;
  }
  if (topic.isError) return <NotAvailable error={topic.error} />;
  const data = topic.data;

  const correct = correctCount(entry);
  const answeredCount = entry ? Object.keys(entry.answers).length : 0;
  const position = index ?? 0;
  const answering = mode !== "review" && !finished;
  // History so far: answered questions, plus the current one while answering.
  const trail = questions.filter(
    (question, i) => entry?.answers[question.id] || (answering && i === position),
  );
  const trailLast = trail.length - 1;

  // The adaptive session's run header (`student-session-screen.tsx`): brand on the left, the
  // learner's status and question history on the right.
  const header = (
    <div className="flex min-w-0 flex-col gap-5 md:flex-row md:items-stretch">
      <StudentBrand
        className="mb-0 shrink-0"
        title="Course Quizzes"
        href={`/students/quiz/${courseId}`}
      />
      <section className="min-w-0 flex-1 rounded-[1.25rem] border border-border/70 bg-white/86 px-5 py-5 shadow-[0_18px_40px_-34px_rgb(19_26_28_/_0.28)] sm:px-6">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0 flex-1 space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="outline" className="rounded-full bg-background px-2.5 py-0.5">
                {data.quiz_title}
              </Badge>
              <Badge className="gap-1 rounded-full bg-primary/10 px-2.5 py-0.5 text-primary hover:bg-primary/10">
                <BookOpenCheck className="size-3.5" />
                {data.topic_name}
              </Badge>
              {auto ? (
                <Badge variant="outline" className="gap-1 rounded-full bg-background px-2.5 py-0.5">
                  <Play className="size-3.5" />
                  Auto mode
                </Badge>
              ) : null}
              {levelled ? (
                <Badge
                  variant="outline"
                  className="gap-1.5 rounded-full bg-background px-2.5 py-0.5"
                >
                  <LevelMeter level={level} />
                  {LEVEL_LABEL[level]}
                </Badge>
              ) : null}
            </div>
            <div className="grid gap-4 md:grid-cols-[minmax(0,18rem)_minmax(0,1fr)] md:items-end">
              <div className="space-y-1">
                <div className="font-medium text-muted-foreground text-sm">Your progress</div>
                <div className="flex items-baseline gap-6">
                  <div className="font-heading font-semibold text-4xl text-foreground tracking-[-0.03em]">
                    {answeredCount}
                    <span className="ml-2 font-medium font-sans text-base text-muted-foreground">
                      answered
                    </span>
                  </div>
                  {answeredCount && showMarks ? (
                    <div className="font-heading font-semibold text-4xl text-foreground tracking-[-0.03em]">
                      {percent(correct, answeredCount)}
                      <span className="ml-1 font-medium font-sans text-base text-muted-foreground">
                        % correct
                      </span>
                    </div>
                  ) : null}
                </div>
              </div>
              <div className="space-y-2.5">
                <div className="space-y-1.5">
                  <div className="flex justify-between text-muted-foreground text-xs">
                    <span>
                      {answering
                        ? `Question ${Math.min(position + 1, total)} of ${total}`
                        : `${answeredCount} of ${total} answered`}
                    </span>
                    {showMarks ? <span>{correct} correct</span> : null}
                  </div>
                  <Progress value={percent(answeredCount, total)} className="h-1.5" />
                </div>
                <QuizTrail
                  questions={trail}
                  answers={entry?.answers ?? {}}
                  current={answering ? trailLast : -1}
                  showMarks={showMarks}
                  onSelect={setPastIndex}
                />
              </div>
            </div>
          </div>
          <Button asChild variant="outline" className="rounded-full bg-white px-4 lg:self-start">
            <Link href={back as Route}>
              <ArrowLeft />
              Back to topics
            </Link>
          </Button>
        </div>
      </section>
      <QuizPastSheet
        index={pastIndex}
        last={trailLast}
        questions={trail}
        answers={entry?.answers ?? {}}
        topicName={data.topic_name}
        showMarks={showMarks}
        onIndexChange={setPastIndex}
      />
    </div>
  );

  if (total === 0) {
    return (
      <div className="w-full space-y-5 pb-8">
        {header}
        <EmptyState title="No questions on this topic yet" />
      </div>
    );
  }

  // Review: every answered question with the student's pick, the key and the feedback.
  if (mode === "review") {
    return (
      <div className="w-full space-y-5 pb-8">
        {header}
        <div className="flex flex-wrap items-center justify-between gap-3">
          {showMarks ? (
            <span className="text-sm">
              Your score{" "}
              <strong className="font-semibold">
                {correct}/{total}
              </strong>{" "}
              <span className="text-muted-foreground">· {percent(correct, total)}%</span>
            </span>
          ) : null}
          {singleAnswer ? null : (
            <RetakeButton
              href={learnHref(courseId, quizId, topicId, "retake", runLevel)}
              variant="outline"
              className="rounded-full px-4"
            />
          )}
        </div>
        {questions.map((question, position) => {
          const stored = entry?.answers[question.id];
          return (
            <QuestionCard
              key={question.id}
              number={position + 1}
              total={total}
              question={question}
              topicName={data.topic_name}
            >
              {stored && !showMarks ? (
                <AnswerRecorded />
              ) : stored ? (
                <>
                  <AnswerKey question={question} answer={stored} />
                  <Feedback answer={stored} />
                </>
              ) : (
                <p className="text-muted-foreground text-sm">Not answered yet.</p>
              )}
            </QuestionCard>
          );
        })}
      </div>
    );
  }

  if (finished) {
    return (
      <div className="w-full space-y-5 pb-8">
        {header}
        {/* The adaptive session's "Practice complete" card, so both end the same way. */}
        <Card className="rounded-[1.5rem] border-emerald-500/25 bg-white/92 shadow-[0_18px_40px_-34px_rgb(19_26_28_/_0.24)]">
          <CardHeader className="gap-2 px-6 py-5">
            <div className="flex items-center gap-2 text-emerald-700 text-sm">
              <CircleCheck className="size-4" />
              Topic complete
            </div>
            <CardTitle className="text-2xl">{data.topic_name}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 px-6 pb-6">
            {showMarks ? (
              <p className="text-muted-foreground text-sm">
                Your score: {correct} of {total} correct · {percent(correct, total)}%.
              </p>
            ) : null}
            <div className="flex flex-wrap gap-2">
              {showMarks ? (
                <Button asChild className="rounded-full px-5">
                  <Link href={learnHref(courseId, quizId, topicId, "review", runLevel)}>
                    <Eye />
                    Review answers
                  </Link>
                </Button>
              ) : null}
              {singleAnswer ? null : (
                <RetakeButton
                  href={learnHref(courseId, quizId, topicId, "retake", runLevel)}
                  variant="outline"
                  className="rounded-full bg-white px-5"
                />
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  const question = questions[position];
  const answer = entry?.answers[question.id] ?? null;

  const retryable = !singleAnswer && answer !== null && canRetry(question, answer);

  const AnswerInput = questionUI(question)?.AnswerInput ?? CodeAnswerInput;
  const canCheck = draft.trim().length > 0 && !answerQuestion.isPending;

  async function check() {
    if (!canCheck) return;
    const result = await answerQuestion.mutateAsync({
      quizId,
      questionId: question.id,
      answer: draft,
      secondsOnQuestion: shownAt.current === null ? null : (Date.now() - shownAt.current) / 1000,
    });
    recordAnswer(topicId, total, question.id, {
      ...result,
      // Withheld on the pre-test and post-test, where no mark is shown (ADR-106).
      score: result.score ?? 0,
      correct: result.correct ?? false,
      // An already-answered study question keeps its first answer, which the server returns.
      answer: result.recorded_answer ?? draft,
      attempts: (answer?.attempts ?? (answer ? 1 : 0)) + 1,
    });
    setRetrying(false);
  }

  function retry() {
    if (!answer) return;
    setDraft(answer.answer);
    answerQuestion.reset();
    setRetrying(true);
  }

  function next() {
    setDraft("");
    setRetrying(false);
    setRevealed(false);
    answerQuestion.reset();
    if (position + 1 < total) setIndex(position + 1);
    else if (auto) continueAuto();
    else setFinished(true);
  }

  const lastLabel = !auto
    ? showMarks
      ? "See score"
      : "Finish"
    : nextTopic
      ? `Next topic: ${nextTopic.name}`
      : "Finish";

  return (
    <div className="w-full space-y-5 pb-8">
      {header}

      <QuestionCard
        number={position + 1}
        total={total}
        question={question}
        topicName={data.topic_name}
        answering={answer === null || retrying}
      >
        {answer && !retrying ? (
          <>
            {showMarks ? (
              <>
                <Feedback answer={answer} showExplanation={!retryable || revealed} />
                {!retryable || revealed ? <AnswerKey question={question} answer={answer} /> : null}
              </>
            ) : (
              <AnswerRecorded />
            )}
            <div className="flex flex-wrap justify-end gap-2">
              {retryable && !revealed ? (
                <>
                  <Button
                    variant="outline"
                    className="rounded-full bg-white px-5"
                    onClick={() => setRevealed(true)}
                  >
                    <Eye />
                    Show solution
                  </Button>
                  <Button className="rounded-full px-5" onClick={retry}>
                    <RotateCcw />
                    Try again
                  </Button>
                </>
              ) : null}
              <Button
                variant={retryable && !revealed ? "outline" : "default"}
                className="rounded-full px-5"
                onClick={next}
              >
                {position + 1 >= total ? lastLabel : "Next question"}
                <ArrowRight />
              </Button>
            </div>
          </>
        ) : (
          <>
            <AnswerInput
              key={question.id}
              question={asServedQuestion(question)}
              value={draft}
              onChange={setDraft}
              onSubmit={() => void check()}
              onRun={(code, stdin) => runQuizCode(quizId, question.id, code, stdin)}
            />
            {answerQuestion.isError ? <QueryError error={answerQuestion.error} /> : null}
            <div className="flex flex-col gap-3 rounded-[1.35rem] border border-border/70 bg-white/70 p-4 shadow-[0_18px_38px_-30px_rgb(19_26_28_/_0.26)] backdrop-blur-sm sm:flex-row sm:items-center sm:justify-between">
              <div className="font-medium text-foreground text-sm">
                {showMarks ? "Ready to check?" : "Ready to submit?"}
              </div>
              <Button
                size="lg"
                className="min-w-44 rounded-full px-5"
                disabled={!canCheck}
                onClick={() => void check()}
              >
                <ArrowRight />
                {showMarks
                  ? answerQuestion.isPending
                    ? "Checking…"
                    : "Check answer"
                  : answerQuestion.isPending
                    ? "Submitting…"
                    : "Submit answer"}
              </Button>
            </div>
          </>
        )}
      </QuestionCard>
    </div>
  );
}

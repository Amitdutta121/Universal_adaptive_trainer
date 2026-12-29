"use client";

/**
 * The RQ1 study page (`/students/study/{courseId}`): one participant's path through consent
 * and a demographics form (Qualtrics), the pre-test, the randomly assigned practice arm (adaptive classroom or static
 * quiz), the post-test and the learning survey (Qualtrics). Each step unlocks once the previous
 * one is done.
 *
 * The participant logs in first (ADR-090): a study account with a username, email and password, and a practice arm drawn at signup. Step completion lives on that account, so it
 * follows the participant to any browser; quiz steps are recorded there once the quiz finishes.
 *
 * In header-auth mode (Keycloak gateway) there is no study account: the gateway user joins with one
 * button, and logging out goes to the gateway's logout URL.
 *
 * Qualtrics hands control back by redirecting to this page with `?completed=consent`,
 * `?completed=demographics` or `?completed=survey` (set as the survey's end-of-survey redirect); the participant can also
 * confirm by hand.
 */

import { ArrowRight, ArrowUpRight, CircleCheck, Lock, LogOut } from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { EmptyState, QueryError, TableSkeleton } from "@/components/query-state";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useIsHeaderMode, useReloadOn401 } from "@/lib/api/auth";
import { useStudentQuiz } from "@/lib/api/quizzes";
import {
  type StudyParticipant,
  type StudyStep,
  useStudyJoin,
  useStudyLogout,
  useStudyParticipant,
  useStudyStep,
} from "@/lib/api/study";
import { BASE_PATH } from "@/lib/env";
import { cn } from "@/lib/utils";
import { useQuizLevel, useQuizProgress } from "../quiz/quiz-progress";
import { GatewayLogoutButton } from "../student-gate";
import { StudyAuth, StudyResetPassword } from "./study-auth";
import {
  qualtricsHref,
  STUDY_OUTLINE,
  type StudyConfig,
  studyFor,
  studyQuizIds,
} from "./study-config";
import { claimStudyBrowser, clearStudyBrowser } from "./study-progress";

const CARD = "rounded-xl border-border/80 bg-white shadow-sm";

/** True once every topic of the quiz that has questions is completed in this browser. */
function useQuizComplete(quizId: number): boolean {
  const quiz = useStudentQuiz(quizId);
  const { level } = useQuizLevel(quizId);
  const levelled = quiz.data?.levelled ?? false;
  const { progress } = useQuizProgress(quizId, levelled ? level : null);
  // On a levelled quiz (ADR-093) a topic is done at the chosen level.
  const topics =
    quiz.data?.topics.filter((topic) =>
      levelled
        ? topic.subtopics.some(
            (sub) => ((sub.difficulty_counts as Record<string, number>)?.[level] ?? 0) > 0,
          )
        : topic.question_count > 0,
    ) ?? [];
  return topics.length > 0 && topics.every((topic) => progress[topic.id]?.completed);
}

type Step = {
  id: string;
  title: string;
  description: string;
  done: boolean;
  /** Where the step happens; external links open in a new tab. */
  href: string | null;
  external?: boolean;
  actionLabel: string;
  /** Shown when the step has no link configured yet. */
  missing?: string;
  /** Steps without a completion signal of their own are confirmed by the participant. */
  confirm?: { step: StudyStep; label: string };
};

/** Steps a developer can skip under `next dev` (never in a production build) to reach later ones. */
const SKIPPABLE: readonly StudyStep[] = ["pretest", "practice", "posttest"];

function StepRow({
  step,
  index,
  locked,
  onConfirm,
}: {
  step: Step;
  index: number;
  locked: boolean;
  onConfirm: (step: StudyStep) => void;
}) {
  return (
    <li className={cn("flex flex-wrap items-center gap-4 px-6 py-5", locked && "opacity-55")}>
      <span
        className={cn(
          "flex size-8 shrink-0 items-center justify-center rounded-full border font-mono text-xs tabular-nums",
          step.done
            ? "border-emerald-600/30 bg-emerald-600/10 text-emerald-800"
            : "border-border text-[rgb(63_90_88)]",
        )}
      >
        {step.done ? <CircleCheck className="size-4" /> : index + 1}
      </span>
      <div className="min-w-0 flex-1 basis-56">
        <div className="font-medium">{step.title}</div>
        <div className="mt-0.5 text-muted-foreground text-sm">
          {locked ? "Finish the previous step first." : step.description}
        </div>
        {!locked && !step.href && step.missing ? (
          <div className="mt-1 text-amber-800 text-xs">{step.missing}</div>
        ) : null}
      </div>
      <div className="flex shrink-0 flex-wrap items-center gap-1.5">
        {locked ? (
          <Lock className="size-4 text-muted-foreground" aria-label="Locked" />
        ) : (
          <>
            {process.env.NODE_ENV === "development" &&
            !step.done &&
            SKIPPABLE.includes(step.id as StudyStep) ? (
              <Button
                size="sm"
                variant="ghost"
                className="rounded-full px-3 text-muted-foreground"
                title="Development only"
                onClick={() => onConfirm(step.id as StudyStep)}
              >
                Skip
              </Button>
            ) : null}
            {step.confirm && !step.done ? (
              <Button
                size="sm"
                variant="ghost"
                className="rounded-full px-3"
                onClick={() => step.confirm && onConfirm(step.confirm.step)}
              >
                {step.confirm.label}
              </Button>
            ) : null}
            {step.href ? (
              <Button
                asChild
                size="sm"
                variant={step.done ? "outline" : "default"}
                className="rounded-full px-4"
              >
                {step.external ? (
                  <a href={step.href} target="_blank" rel="noopener noreferrer">
                    {step.actionLabel}
                    <ArrowUpRight />
                  </a>
                ) : (
                  <Link href={step.href as Route}>
                    {step.actionLabel}
                    <ArrowRight />
                  </Link>
                )}
              </Button>
            ) : (
              <Button size="sm" className="rounded-full px-4" disabled>
                {step.actionLabel}
              </Button>
            )}
          </>
        )}
      </div>
    </li>
  );
}

/** Header mode's stand-in for the account forms: the gateway user joins the study directly. */
function StudyJoin({ courseId }: { courseId: number }) {
  const join = useStudyJoin();
  useReloadOn401(join.error);
  return (
    <Card className={CARD}>
      <CardContent className="space-y-4 py-2">
        <Button
          className="h-10 w-full rounded-full"
          disabled={join.isPending}
          onClick={() => join.mutate(courseId)}
        >
          Join the study
          <ArrowRight />
        </Button>
        {join.isError ? <QueryError error={join.error} /> : null}
      </CardContent>
    </Card>
  );
}

function StudyWelcome({ courseId, headerMode }: { courseId: number; headerMode: boolean }) {
  return (
    // `px-[1.1rem]` is the shell header's own inset, so the columns line up with the brand mark.
    <div className="grid w-full gap-x-12 gap-y-8 px-[1.1rem] lg:grid-cols-[minmax(0,1fr)_24rem] lg:items-start">
      <header className="max-w-xl space-y-3 lg:col-start-1 lg:row-start-1">
        <h1 className="font-heading font-semibold text-3xl tracking-[-0.03em] sm:text-4xl">
          Join the Python learning study
        </h1>
        <p className="text-pretty text-muted-foreground leading-7">
          A research study on how students learn Python. You take a test, practise, take a second
          test and answer two surveys, possibly over several days.
        </p>
      </header>

      <div className="space-y-3 lg:col-start-2 lg:row-span-2 lg:row-start-1">
        {headerMode ? (
          <StudyJoin courseId={courseId} />
        ) : (
          <StudyAuth courseId={courseId} cardClassName={CARD} />
        )}
        <p className="px-1 text-muted-foreground text-xs">
          Your progress is saved, so you can stop and come back on any device.
        </p>
      </div>

      <section aria-labelledby="study-outline" className="max-w-xl lg:col-start-1 lg:row-start-2">
        <h2 id="study-outline" className="mb-2 font-medium text-sm">
          What you will do
        </h2>
        <ol className="divide-y divide-border/60 border-border/60 border-y">
          {STUDY_OUTLINE.map((step, index) => (
            <li key={step.title} className="flex items-baseline gap-4 py-2.5 text-sm">
              <span className="w-4 shrink-0 text-muted-foreground tabular-nums">{index + 1}</span>
              <span className="min-w-0">
                <span className="font-medium">{step.title}</span>
                {step.description ? (
                  <span className="text-muted-foreground"> · {step.description}</span>
                ) : null}
              </span>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}

export function StudyResetScreen({ courseId, token }: { courseId: number; token: string }) {
  if (!studyFor(courseId)) {
    return (
      <EmptyState
        title="There is no study for this course"
        hint="Ask your instructor for the current study link."
      />
    );
  }
  return (
    <div className="w-full max-w-md space-y-6 px-[1.1rem]">
      <h1 className="font-heading font-semibold text-3xl tracking-[-0.03em]">
        Choose a new password
      </h1>
      <StudyResetPassword courseId={courseId} token={token} cardClassName={CARD} />
    </div>
  );
}

export function StudyScreen({ courseId, completed }: { courseId: number; completed?: string }) {
  const study = studyFor(courseId);
  const me = useStudyParticipant(study ? courseId : null);
  const headerMode = useIsHeaderMode();
  const participant = me.data ?? null;

  // A different participant than last time on this browser starts with no quiz answers. The
  // steps mount only after that, so they never read the previous participant's answers.
  const code = participant?.code;
  const [claimed, setClaimed] = useState<string | null>(null);
  useEffect(() => {
    if (!code || !study) return;
    claimStudyBrowser(courseId, code, studyQuizIds(study));
    setClaimed(code);
  }, [code, courseId, study]);

  if (!study) {
    return (
      <EmptyState
        title="There is no study for this course"
        hint="Ask your instructor for the current study link."
      />
    );
  }
  if (me.isPending || headerMode === undefined) return <TableSkeleton rows={5} />;
  if (me.isError) return <QueryError error={me.error} />;

  if (!participant) return <StudyWelcome courseId={courseId} headerMode={headerMode} />;
  if (claimed !== participant.code) return <TableSkeleton rows={5} />;

  return (
    <ParticipantSteps
      key={participant.code}
      courseId={courseId}
      study={study}
      participant={participant}
      completed={completed}
      headerMode={headerMode}
    />
  );
}

function ParticipantSteps({
  courseId,
  study,
  participant,
  completed,
  headerMode,
}: {
  courseId: number;
  study: StudyConfig;
  participant: StudyParticipant;
  completed?: string;
  headerMode: boolean;
}) {
  const router = useRouter();
  const markStep = useStudyStep(courseId);
  const mark = markStep.mutate;
  const logout = useStudyLogout(courseId);
  const pretestDone = useQuizComplete(study.pretestQuizId);
  const staticDone = useQuizComplete(study.staticQuizId);
  const posttestDone = useQuizComplete(study.posttestQuizId);
  // The researcher opens the post-test by publishing its quiz and closes it by unpublishing it
  // (ADR-092); an unpublished quiz is not found on the student link.
  const posttestQuiz = useStudentQuiz(study.posttestQuizId);
  const posttestOpen = posttestQuiz.isSuccess;

  // A Qualtrics end-of-survey redirect: record it, then drop the flag from the address bar.
  const handledReturn = useRef(false);
  useEffect(() => {
    if (handledReturn.current) return;
    handledReturn.current = true;
    if (completed === "consent" || completed === "demographics" || completed === "survey") {
      if (!participant.steps[completed]) mark({ step: completed, done: true });
      router.replace(`/students/study/${courseId}` as Route);
    }
  }, [completed, participant, mark, router, courseId]);

  // Quiz steps finish in this browser (the quiz link is anonymous); record them on the account.
  const { arm, steps: serverSteps } = participant;
  const marking = markStep.isPending;
  useEffect(() => {
    if (marking) return;
    const finished: [StudyStep, boolean][] = [
      ["pretest", pretestDone],
      ["practice", arm === "static" && staticDone],
      ["posttest", posttestDone],
    ];
    const next = finished.find(([step, done]) => done && !serverSteps[step]);
    if (next) mark({ step: next[0], done: true });
  }, [serverSteps, arm, pretestDone, posttestDone, staticDone, mark, marking]);

  const participantId = participant.code;
  const done = participant.steps;
  // Qualtrics returns the participant here (`ret`); this screen only renders in the browser.
  const origin = typeof window === "undefined" ? "" : window.location.origin + BASE_PATH;
  const steps: Step[] = [
    {
      id: "consent",
      title: "Consent",
      description: "Read the study information and give your consent on the Qualtrics form.",
      done: Boolean(done.consent),
      href: study.consentUrl
        ? qualtricsHref(study.consentUrl, participantId, courseId, "consent", origin)
        : null,
      external: true,
      actionLabel: "Open consent form",
      missing: "The consent form link is not configured yet.",
      confirm: { step: "consent", label: "I have submitted it" },
    },
    {
      id: "demographics",
      title: "Demographic Survey",
      description: "A few background questions on a short Qualtrics form.",
      done: Boolean(done.demographics),
      href: study.demographicsUrl
        ? qualtricsHref(study.demographicsUrl, participantId, courseId, "demographics", origin)
        : null,
      external: true,
      actionLabel: "Open form",
      missing: "The form link is not configured yet.",
      confirm: { step: "demographics", label: "I have submitted it" },
    },
    {
      id: "pretest",
      title: "Pre-test",
      description: "A short test of what you know now. Answer on your own.",
      done: Boolean(done.pretest) || pretestDone,
      href: `/students/quiz/${courseId}/${study.pretestQuizId}`,
      actionLabel: done.pretest || pretestDone ? "Review" : "Start pre-test",
    },
    participant.arm === "adaptive"
      ? {
          id: "practice",
          title: "Practice",
          description: "Practise with questions chosen for you as you answer.",
          done: Boolean(done.practice),
          // `study` makes the classroom train as the participant's own learner, no join form.
          href: `${study.adaptiveHref}&study=${courseId}`,
          actionLabel: "Open practice",
          confirm: { step: "practice", label: "I have finished" },
        }
      : {
          id: "practice",
          title: "Practice",
          description: "Practise with a set of questions on each topic.",
          done: Boolean(done.practice) || staticDone,
          href: `/students/quiz/${courseId}/${study.staticQuizId}`,
          actionLabel: done.practice || staticDone ? "Review" : "Open practice",
        },
    {
      id: "posttest",
      title: "Post-test",
      description: "A short test of what you know after practising. Answer on your own.",
      done: Boolean(done.posttest) || posttestDone,
      href: posttestOpen ? `/students/quiz/${courseId}/${study.posttestQuizId}` : null,
      actionLabel: done.posttest || posttestDone ? "Review" : "Start post-test",
      missing:
        done.posttest || posttestDone
          ? "The post-test is closed."
          : posttestQuiz.isPending
            ? undefined
            : "The post-test is not open yet. The researchers open it at the end of the practice period.",
    },
    {
      id: "survey",
      title: "Learning survey",
      description: "Tell us about your learning experience on the Qualtrics survey.",
      done: Boolean(done.survey),
      href: study.surveyUrl
        ? qualtricsHref(study.surveyUrl, participantId, courseId, "survey", origin)
        : null,
      external: true,
      actionLabel: "Open survey",
      missing: "The survey link is not configured yet.",
      confirm: { step: "survey", label: "I have submitted it" },
    },
  ];
  const finished = steps.filter((step) => step.done).length;
  const isLocked = (index: number) => steps.slice(0, index).some((step) => !step.done);

  const signOut = () =>
    logout.mutate(undefined, {
      onSuccess: () => clearStudyBrowser(courseId, studyQuizIds(study)),
    });

  return (
    <div className="mx-auto w-full max-w-3xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="space-y-2">
          <p className="student-shell__eyebrow">Learning study</p>
          <h1 className="font-heading font-semibold text-3xl tracking-[-0.03em]">
            Your study steps
          </h1>
          <p className="text-muted-foreground leading-6">
            {participant.display_name || participant.username} · Participant ID{" "}
            <span className="font-medium font-mono text-foreground">{participantId}</span>
          </p>
        </div>
        {headerMode ? (
          <GatewayLogoutButton />
        ) : (
          <Button
            variant="outline"
            size="sm"
            className="rounded-full px-4"
            onClick={signOut}
            disabled={logout.isPending}
          >
            <LogOut />
            Log out
          </Button>
        )}
      </div>

      <Card className={CARD}>
        <CardContent className="space-y-2 py-1">
          <div className="flex justify-between text-sm">
            <span>
              <strong className="font-semibold">{finished}</strong>
              <span className="text-muted-foreground"> of {steps.length} steps completed</span>
            </span>
          </div>
          <Progress value={(finished / steps.length) * 100} className="h-2" />
        </CardContent>
      </Card>

      <Card className={CARD}>
        <CardContent className="px-0 py-0">
          <ol className="divide-y divide-border/60">
            {steps.map((step, index) => (
              <StepRow
                key={step.id}
                step={step}
                index={index}
                locked={isLocked(index)}
                onConfirm={(confirmed) => mark({ step: confirmed, done: true })}
              />
            ))}
          </ol>
        </CardContent>
      </Card>
      {markStep.isError ? <QueryError error={markStep.error} /> : null}
      {logout.isError ? <QueryError error={logout.error} /> : null}
    </div>
  );
}

"use client";

/**
 * The student home in header-auth mode (`/students`): each study on offer with the participant's
 * progress through its steps.
 * Course names come from the public student quiz list (`/api/student-quizzes/courses/{id}`),
 * else "Course {id}".
 */

import { ArrowRight, Check } from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { QueryError } from "@/components/query-state";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useReloadOn401, type WhoAmI } from "@/lib/api/auth";
import { useStudentQuizList } from "@/lib/api/quizzes";
import {
  type StudyMembership,
  type StudyParticipant,
  useStudyJoin,
  useStudyMine,
} from "@/lib/api/study";
import { cn } from "@/lib/utils";
import { GatewayLogoutButton, StudentGate } from "./student-gate";
import { STUDY_OUTLINE, studyCourseIds } from "./study/study-config";

const CARD = "rounded-xl border-border/80 bg-white shadow-sm";

/** The name to greet with: a display name set on any joined study, else the gateway's name. */
export function greetingName(whoami: WhoAmI, mine: StudyMembership[] | undefined): string {
  const chosen = mine?.find((m) => m.participant.display_name)?.participant.display_name;
  return chosen || whoami.name || whoami.email;
}

export function StudentHome() {
  return <StudentGate>{(whoami) => <StudyList whoami={whoami} />}</StudentGate>;
}

function StudyList({ whoami }: { whoami: WhoAmI }) {
  const router = useRouter();
  const mine = useStudyMine(true);
  const join = useStudyJoin();
  useReloadOn401(mine.error ?? join.error);
  const memberships = new Map(mine.data?.map((m) => [m.course_id, m.participant]));

  return (
    <div className="mx-auto w-full max-w-3xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="space-y-2">
          <p className="student-shell__eyebrow">Learning study</p>
          <h1 className="font-heading font-semibold text-3xl tracking-[-0.03em]">
            Hi, {greetingName(whoami, mine.data)}
          </h1>
        </div>
        <div className="flex items-center gap-1.5">
          {memberships.size > 0 ? (
            <Button asChild variant="outline" size="sm" className="rounded-full px-4">
              <Link href={"/students/profile" as Route}>Profile</Link>
            </Button>
          ) : null}
          <GatewayLogoutButton />
        </div>
      </div>

      {mine.isError ? <QueryError error={mine.error} /> : null}
      {studyCourseIds().map((courseId) => (
        <StudyCard
          key={courseId}
          courseId={courseId}
          participant={memberships.get(courseId)}
          loading={mine.isPending}
          joining={join.isPending && join.variables === courseId}
          onJoin={() =>
            join.mutate(courseId, {
              onSuccess: () => router.push(`/students/study/${courseId}` as Route),
            })
          }
        />
      ))}
      {join.isError ? <QueryError error={join.error} /> : null}
    </div>
  );
}

function StudyCard({
  courseId,
  participant,
  loading,
  joining,
  onJoin,
}: {
  courseId: number;
  participant: StudyParticipant | undefined;
  loading: boolean;
  joining: boolean;
  onJoin: () => void;
}) {
  const course = useStudentQuizList(courseId);
  const name = course.data?.course_name ?? `Course ${courseId}`;
  const done = (step: string) => Boolean(participant?.steps[step]);
  const finished = STUDY_OUTLINE.filter((item) => done(item.step)).length;
  const next = STUDY_OUTLINE.find((item) => !done(item.step));

  return (
    <Card className={CARD}>
      <CardContent className="px-0 py-0">
        <div className="space-y-4 px-6 py-5">
          <div className="flex flex-wrap items-center gap-4">
            <div className="min-w-0 flex-1 basis-56">
              <h2 className="font-heading font-semibold text-xl tracking-[-0.02em]">{name}</h2>
              <p className="mt-1 text-muted-foreground text-sm">
                {participant
                  ? next
                    ? `Next: ${next.title}`
                    : "All steps completed"
                  : "A research study on how students learn Python."}
              </p>
            </div>
            {participant ? (
              <Button asChild className="rounded-full px-5">
                <Link href={`/students/study/${courseId}` as Route}>
                  {next ? "Continue" : "Review"}
                  <ArrowRight />
                </Link>
              </Button>
            ) : (
              <Button className="rounded-full px-5" disabled={loading || joining} onClick={onJoin}>
                Join
                <ArrowRight />
              </Button>
            )}
          </div>
          {participant ? (
            <div className="space-y-1.5">
              <Progress value={(finished / STUDY_OUTLINE.length) * 100} className="h-2" />
              <p className="text-muted-foreground text-xs tabular-nums">
                {finished} of {STUDY_OUTLINE.length} steps completed
              </p>
            </div>
          ) : null}
        </div>
        <ol className="grid border-border/60 border-t px-6 py-3 sm:grid-flow-col sm:grid-cols-2 sm:grid-rows-3 sm:gap-x-8">
          {STUDY_OUTLINE.map((item, index) => (
            <li key={item.step} className="flex items-center gap-3 py-2 text-sm">
              <span
                className={cn(
                  "flex size-6 shrink-0 items-center justify-center rounded-full border font-mono text-[0.7rem] tabular-nums",
                  done(item.step)
                    ? "border-emerald-600/30 bg-emerald-600/10 text-emerald-800"
                    : "border-border text-[rgb(63_90_88)]",
                )}
              >
                {done(item.step) ? <Check className="size-3.5" aria-label="Done" /> : index + 1}
              </span>
              <span className={cn(participant && item === next && "font-medium")}>
                {item.title}
              </span>
            </li>
          ))}
        </ol>
      </CardContent>
    </Card>
  );
}

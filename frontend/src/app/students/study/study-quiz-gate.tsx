"use client";

/**
 * A study quiz (pre-test, post-test, static practice) is answered logged in (ADR-091), so every
 * answer is recorded for the participant. Any other quiz on the quiz link passes straight through.
 */

import type { Route } from "next";
import Link from "next/link";
import { type ReactNode, useEffect, useState } from "react";
import { EmptyState, QueryError, TableSkeleton } from "@/components/query-state";
import { Button } from "@/components/ui/button";
import { useStudyParticipant } from "@/lib/api/study";
import { studyFor, studyPhase, studyQuizIds } from "./study-config";
import { claimStudyBrowser } from "./study-progress";

export function StudyQuizGate({
  courseId,
  quizId,
  children,
}: {
  courseId: number;
  quizId: number;
  children: ReactNode;
}) {
  const inStudy = studyPhase(courseId, quizId) !== null;
  const me = useStudyParticipant(inStudy ? courseId : null);
  const code = me.data?.code;

  // Another participant than this browser's last one must not see (or resume) their answers.
  const [claimed, setClaimed] = useState<string | null>(null);
  useEffect(() => {
    const study = studyFor(courseId);
    if (!code || !study) return;
    claimStudyBrowser(courseId, code, studyQuizIds(study));
    setClaimed(code);
  }, [code, courseId]);

  if (!inStudy) return <>{children}</>;
  if (me.isPending) return <TableSkeleton rows={4} />;
  if (me.isError) return <QueryError error={me.error} />;
  if (!me.data) {
    return (
      <div className="mx-auto w-full max-w-xl space-y-4">
        <EmptyState
          title="Log in to the study first"
          hint="This quiz is part of the learning study."
        />
        <div className="flex justify-center">
          <Button asChild className="rounded-full px-5">
            <Link href={`/students/study/${courseId}` as Route}>Go to the study</Link>
          </Button>
        </div>
      </div>
    );
  }
  if (claimed !== me.data.code) return <TableSkeleton rows={4} />;
  return <>{children}</>;
}

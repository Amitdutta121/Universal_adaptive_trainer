"use client";

/**
 * What a learner trains next in a classroom (ADR-085): auto mode, the whole syllabus in order
 * as before, or Learn on one topic, a focused adaptive run of a few questions. Subtopics are
 * never shown: within a topic the engine picks them by the learner's weakness.
 */

import { ArrowRight, Loader2, Route as RouteIcon } from "lucide-react";
import { QueryError, TableSkeleton } from "@/components/query-state";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useClassroomSyllabus } from "@/lib/api/queries";

const CARD = "border-border/70";

export function TrainingPicker({
  setVersionId,
  learnerToken,
  onStart,
  starting,
}: {
  setVersionId: number;
  learnerToken: string | null;
  /** `undefined` starts auto mode; a topic id starts Learn on it. */
  onStart: (focusTopicId?: number) => void;
  /** The choice being started: `"auto"`, a topic id, or `null`. */
  starting: "auto" | number | null;
}) {
  const syllabus = useClassroomSyllabus(setVersionId, learnerToken);
  const busy = starting !== null;

  return (
    <section className="mx-auto w-full max-w-4xl space-y-4">
      <h2 className="font-heading font-semibold text-2xl tracking-[-0.02em]">
        Choose what to train
      </h2>

      <Card className={CARD}>
        <CardContent className="flex flex-col gap-4 py-1 sm:flex-row sm:items-center">
          <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
            <RouteIcon className="size-5" />
          </span>
          <div className="min-w-0 flex-1">
            <div className="font-heading font-semibold text-lg">Auto mode</div>
            <p className="text-muted-foreground text-sm">
              Auto-adapts across the whole syllabus.
            </p>
          </div>
          <Button
            className="rounded-full px-5"
            disabled={busy}
            onClick={() => onStart(undefined)}
          >
            {starting === "auto" ? <Loader2 className="animate-spin" /> : <ArrowRight />}
            Start auto mode
          </Button>
        </CardContent>
      </Card>

      {syllabus.isPending ? <TableSkeleton rows={4} /> : null}
      {syllabus.isError ? <QueryError error={syllabus.error} /> : null}
      {syllabus.data ? (
        <Card className={CARD}>
          <CardContent className="px-0 py-0">
            <div className="border-border/60 border-b px-6 pb-3 text-muted-foreground text-sm">
              Choose a topic and learn through questions that adapt to your progress.
            </div>
            <ul className="divide-y divide-border/60">
              {syllabus.data.topics.map((topic, index) => {
                const mastery = topic.mastery == null ? null : Math.round(topic.mastery * 100);
                return (
                  <li key={topic.id} className="flex items-center gap-4 px-6 py-4">
                    <span className="w-6 shrink-0 font-mono text-muted-foreground text-xs tabular-nums">
                      {String(index + 1).padStart(2, "0")}
                    </span>
                    <div className="min-w-0 flex-1 space-y-1.5">
                      <div className="font-medium">{topic.name}</div>
                      <div className="flex items-center gap-3 text-muted-foreground text-xs">
                        {mastery === null ? (
                          <span>Not started</span>
                        ) : (
                          <>
                            <Progress value={mastery} className="h-1.5 w-28" />
                            <span>Mastery {mastery}%</span>
                          </>
                        )}
                      </div>
                    </div>
                    <Button
                      size="sm"
                      variant={topic.available ? "default" : "outline"}
                      className="rounded-full px-4"
                      disabled={!topic.available || busy}
                      onClick={() => onStart(topic.id)}
                    >
                      Learn
                      {starting === topic.id ? (
                        <Loader2 className="animate-spin" />
                      ) : (
                        <ArrowRight />
                      )}
                    </Button>
                  </li>
                );
              })}
            </ul>
          </CardContent>
        </Card>
      ) : null}
    </section>
  );
}

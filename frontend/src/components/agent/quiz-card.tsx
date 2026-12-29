"use client";

/**
 * What `create_quiz`, `add_quiz_questions` and `publish_quiz` show in the chat: the quiz as it
 * now stands, with Open to preview every question (answer key and feedback) in a modal, the
 * same view the Quizzes editor shows.
 */

import { ClipboardList, ExternalLink, Eye } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { QuestionView } from "@/app/courses/[courseId]/quizzes/[quizId]/quiz-editor-screen";
import { QueryError, TableSkeleton } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useQuiz } from "@/lib/api/quizzes";
import { useCoursePath } from "@/lib/use-course";

/** The fields of the tools' `SavedQuiz` result the card reads. */
export type SavedQuiz = {
  quiz_id: number;
  title: string;
  status: string;
  question_count: number;
  subtopic_count: number;
};

function StatusBadge({ status }: { status: string }) {
  return status === "published" ? (
    <Badge className="bg-emerald-600/10 text-emerald-700 dark:text-emerald-300">Published</Badge>
  ) : (
    <Badge variant="outline">Draft</Badge>
  );
}

function QuizPreview({ quizId }: { quizId: number }) {
  const quiz = useQuiz(quizId);
  if (quiz.isPending) return <TableSkeleton rows={4} />;
  if (quiz.isError) return <QueryError error={quiz.error} />;
  const byId = new Map<number, typeof quiz.data.questions>();
  for (const question of quiz.data.questions) {
    byId.set(question.subtopic_id, [...(byId.get(question.subtopic_id) ?? []), question]);
  }
  return (
    <div className="space-y-7">
      {quiz.data.topics.map((topic, index) => {
        const subtopics = topic.subtopics.filter((sub) => byId.has(sub.id));
        if (subtopics.length === 0) return null;
        return (
          <section key={topic.id} className="space-y-4">
            <h3 className="border-border/70 border-b pb-2 font-heading font-semibold text-sm">
              <span className="mr-2 text-muted-foreground tabular-nums">{index + 1}</span>
              {topic.name}
            </h3>
            {subtopics.map((sub) => (
              <div key={sub.id} className="space-y-2">
                <h4 className="font-medium text-muted-foreground text-xs uppercase tracking-[0.12em]">
                  {sub.name}
                </h4>
                <ol className="space-y-2">
                  {(byId.get(sub.id) ?? []).map((question, position) => (
                    <li key={question.id} className="rounded-lg border border-border/70 p-4">
                      <QuestionView question={question} number={position + 1} />
                    </li>
                  ))}
                </ol>
              </div>
            ))}
          </section>
        );
      })}
    </div>
  );
}

/**
 * The quiz as it stands now, read by id: an approved tool's stored result is only the
 * approval (`{"approved": true}`), so `publish_quiz` passes its argument and no snapshot.
 */
export function QuizCard({
  quizId,
  saved,
  publishing = false,
}: {
  quizId: number;
  saved?: SavedQuiz | null;
  /** From `publish_quiz`: refetch until the server has actually published it. */
  publishing?: boolean;
}) {
  const live = useQuiz(quizId, { untilPublished: publishing });
  if (live.isError) {
    return (
      <p className="my-2 rounded-lg border border-dashed p-3 text-muted-foreground text-xs">
        This quiz was deleted.
      </p>
    );
  }
  const quiz: SavedQuiz | null = live.data
    ? {
        quiz_id: quizId,
        title: live.data.title,
        status: live.data.status,
        question_count: live.data.question_count,
        subtopic_count: live.data.subtopic_count,
      }
    : (saved ?? null);
  if (!quiz) return null;
  return <QuizCardView quiz={quiz} />;
}

function QuizCardView({ quiz }: { quiz: SavedQuiz }) {
  const [open, setOpen] = useState(false);
  const path = useCoursePath();
  return (
    <>
      <section className="my-2 flex items-center gap-3 rounded-lg border bg-card p-3">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-md bg-primary/10 text-primary">
          <ClipboardList className="size-4" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="truncate font-medium text-card-foreground text-sm">{quiz.title}</span>
            <StatusBadge status={quiz.status} />
          </div>
          <div className="text-muted-foreground text-xs">
            {quiz.question_count} questions · {quiz.subtopic_count} subtopics
          </div>
        </div>
        <Button size="sm" variant="outline" onClick={() => setOpen(true)}>
          <Eye />
          Open
        </Button>
      </section>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="flex max-h-[85vh] flex-col gap-0 p-0 sm:max-w-3xl">
          <DialogHeader className="border-b px-6 py-4">
            <div className="flex items-center gap-2 pr-8">
              <DialogTitle className="truncate">{quiz.title}</DialogTitle>
              <StatusBadge status={quiz.status} />
            </div>
            <DialogDescription className="flex flex-wrap items-center justify-between gap-2">
              <span>
                {quiz.question_count} questions across {quiz.subtopic_count} subtopics
              </span>
              <Link
                href={path(`/quizzes/${quiz.quiz_id}`)}
                className="inline-flex items-center gap-1 text-primary hover:underline"
              >
                Edit on Quizzes page
                <ExternalLink className="size-3.5" />
              </Link>
            </DialogDescription>
          </DialogHeader>
          <div className="min-h-0 flex-1 overflow-y-auto px-6 py-5">
            {open ? <QuizPreview quizId={quiz.quiz_id} /> : null}
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}

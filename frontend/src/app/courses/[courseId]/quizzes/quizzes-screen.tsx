"use client";

import { Eye, EyeOff, Link as LinkIcon, MessageSquare, Pencil, Trash2 } from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { CopyButton } from "@/components/copy-button";
import { PageHeader } from "@/components/page-header";
import { EmptyState, QueryError, TableSkeleton } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { Schemas } from "@/lib/api/types";
import { useDeleteQuiz, useQuizzes, useSetQuizPublished } from "@/lib/api/quizzes";
import { useCourseId, useCoursePath } from "@/lib/use-course";
import { BASE_PATH } from "@/lib/env";
import { SECTIONS_BY_KEY } from "@/lib/navigation";

type QuizSummary = Schemas["QuizSummaryOut"];

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(new Date(value));
}

export function QuizStatusBadge({ status }: { status: QuizSummary["status"] }) {
  return status === "published" ? (
    <Badge className="bg-emerald-600/10 text-emerald-700 dark:text-emerald-300">Published</Badge>
  ) : (
    <Badge variant="outline">Draft</Badge>
  );
}

/** The course's student quiz link, absolute once the page knows its origin. */
export function useStudentQuizLink(courseId: number) {
  const [origin, setOrigin] = useState("");
  useEffect(() => setOrigin(window.location.origin), []);
  const path = `/students/quiz/${courseId}`;
  return { path, url: origin ? `${origin}${BASE_PATH}${path}` : path };
}

export function DeleteQuizDialog({
  quiz,
  onOpenChange,
  onDeleted,
}: {
  quiz: { id: number; title: string } | null;
  onOpenChange: (open: boolean) => void;
  onDeleted?: () => void;
}) {
  const deleteQuiz = useDeleteQuiz();
  async function remove() {
    if (!quiz) return;
    try {
      await deleteQuiz.mutateAsync(quiz.id);
      toast.success(`Deleted “${quiz.title}”`);
      onOpenChange(false);
      onDeleted?.();
    } catch (error) {
      toast.error("Could not delete this quiz", {
        description: error instanceof Error ? error.message : undefined,
      });
    }
  }
  return (
    <Dialog open={quiz !== null} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Delete “{quiz?.title}”?</DialogTitle>
          <DialogDescription>
            Its questions are removed and students can no longer open it.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button variant="destructive" disabled={deleteQuiz.isPending} onClick={remove}>
            <Trash2 />
            {deleteQuiz.isPending ? "Deleting…" : "Delete quiz"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function QuizzesScreen() {
  const section = SECTIONS_BY_KEY.quizzes;
  const courseId = useCourseId();
  const path = useCoursePath();
  const quizzes = useQuizzes();
  const setPublished = useSetQuizPublished();
  const [toDelete, setToDelete] = useState<QuizSummary | null>(null);
  const link = useStudentQuizLink(courseId);
  const rows = quizzes.data?.quizzes ?? [];
  const publishedCount = rows.filter((quiz) => quiz.status === "published").length;

  async function togglePublished(quiz: QuizSummary) {
    const published = quiz.status !== "published";
    try {
      await setPublished.mutateAsync({ quizId: quiz.id, published });
      toast.success(published ? `Published “${quiz.title}”` : `Unpublished “${quiz.title}”`);
    } catch (error) {
      toast.error(published ? "Could not publish" : "Could not unpublish", {
        description: error instanceof Error ? error.message : undefined,
      });
    }
  }

  return (
    <>
      <PageHeader
        title={section.label}
        summary="Fixed questions per subtopic with fixed feedback, separate from adaptive training."
        showTaxonomySelector={false}
        actions={
          <Button asChild size="sm">
            <Link href={path("/assistant")}>
              <MessageSquare />
              Create with assistant
            </Link>
          </Button>
        }
      />

      <div className="space-y-4">
        <Card className="border-border/70">
          <CardHeader className="gap-2">
            <div className="flex items-center gap-2 text-muted-foreground text-xs uppercase tracking-[0.18em]">
              <LinkIcon className="size-3.5" />
              Student quiz link
            </div>
            <CardTitle className="font-normal text-base text-muted-foreground">
              {publishedCount === 1 ? "1 published quiz" : `${publishedCount} published quizzes`}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-col gap-2 md:flex-row">
              <Input
                aria-label="Student quiz link"
                value={link.url}
                readOnly
                className="font-mono text-xs"
              />
              <div className="flex gap-2">
                <CopyButton text={link.url} label="Copy link" copiedLabel="Copied" />
                <Button asChild variant="secondary" size="sm">
                  <Link href={link.path as Route} target="_blank">
                    Open
                  </Link>
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="border-border/70">
          <CardContent className="pt-2">
            {quizzes.isPending ? (
              <TableSkeleton rows={3} />
            ) : quizzes.isError ? (
              <QueryError error={quizzes.error} />
            ) : rows.length === 0 ? (
              <EmptyState
                title="No quizzes yet"
                hint="Ask the assistant to make a quiz from the approved syllabus."
              />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Quiz</TableHead>
                    <TableHead>Syllabus</TableHead>
                    <TableHead className="text-right">Questions</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Updated</TableHead>
                    <TableHead className="text-right">
                      <span className="sr-only">Actions</span>
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {rows.map((quiz) => (
                    <TableRow key={quiz.id}>
                      <TableCell className="max-w-80">
                        <Link
                          href={path(`/quizzes/${quiz.id}`)}
                          className="font-medium hover:underline"
                        >
                          {quiz.title}
                        </Link>
                        {quiz.description ? (
                          <div className="truncate text-muted-foreground text-xs">
                            {quiz.description}
                          </div>
                        ) : null}
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {quiz.curriculum_label}
                      </TableCell>
                      <TableCell className="text-right tabular-nums">
                        {quiz.question_count}
                        <span className="ml-1 text-muted-foreground text-xs">
                          / {quiz.subtopic_count} subtopics
                        </span>
                      </TableCell>
                      <TableCell>
                        <QuizStatusBadge status={quiz.status} />
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {formatDate(quiz.updated_at)}
                      </TableCell>
                      <TableCell>
                        <div className="flex justify-end gap-1">
                          <Button asChild variant="ghost" size="sm">
                            <Link href={path(`/quizzes/${quiz.id}`)}>
                              <Pencil />
                              Edit
                            </Link>
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            disabled={setPublished.isPending}
                            onClick={() => void togglePublished(quiz)}
                          >
                            {quiz.status === "published" ? <EyeOff /> : <Eye />}
                            {quiz.status === "published" ? "Unpublish" : "Publish"}
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon-sm"
                            title="Delete"
                            className="text-muted-foreground hover:text-destructive"
                            onClick={() => setToDelete(quiz)}
                          >
                            <Trash2 />
                            <span className="sr-only">Delete {quiz.title}</span>
                          </Button>
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </div>

      <DeleteQuizDialog quiz={toDelete} onOpenChange={(open) => !open && setToDelete(null)} />
    </>
  );
}

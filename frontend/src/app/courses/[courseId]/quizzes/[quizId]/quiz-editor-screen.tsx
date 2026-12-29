"use client";

import {
  ArrowLeft,
  Check,
  ExternalLink,
  Eye,
  EyeOff,
  Pencil,
  Plus,
  Trash2,
  X,
} from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/page-header";
import { PromptText } from "@/components/prompt-text";
import { QuestionCode } from "@/components/question-code";
import { asStimulus, StimulusRenderer } from "@/components/stimulus/stimulus-renderer";
import { QueryError, TableSkeleton } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  type QuizDetail,
  type QuizQuestion,
  type QuizQuestionInput,
  useAddQuizQuestion,
  useDeleteQuizQuestion,
  useQuiz,
  useSetQuizPublished,
  useUpdateQuiz,
  useUpdateQuizQuestion,
} from "@/lib/api/quizzes";
import { questionTypeLabel, questionUI } from "@/lib/question-types/registry";
import { useCourseId, useCoursePath } from "@/lib/use-course";
import { cn } from "@/lib/utils";
import { DeleteQuizDialog, QuizStatusBadge } from "../quizzes-screen";

const LETTERS = "ABCDEF";
const MAX_OPTIONS = 6;

function errorText(error: unknown) {
  if (error && typeof error === "object" && "detail" in error && error.detail) {
    return String(error.detail);
  }
  return error instanceof Error ? error.message : undefined;
}

type Content = Record<string, unknown>;

function text(content: Content, key: string): string {
  const value = content[key];
  return typeof value === "string" ? value : "";
}

/** The type's own answer fields: the content without the prompt and feedback, as JSON. */
function answerFieldsJson(content: Content): string {
  const { prompt: _prompt, explanation: _explanation, ...rest } = content;
  return JSON.stringify(rest, null, 2);
}

function FormActions({
  valid,
  saving,
  onCancel,
  onSave,
}: {
  valid: boolean;
  saving: boolean;
  onCancel: () => void;
  onSave: () => void;
}) {
  return (
    <div className="flex justify-end gap-2">
      <Button type="button" variant="ghost" onClick={onCancel}>
        Cancel
      </Button>
      <Button type="button" disabled={!valid || saving} onClick={onSave}>
        {saving ? "Saving…" : "Save question"}
      </Button>
    </div>
  );
}

function PromptAndFeedback({
  prompt,
  explanation,
  onPrompt,
  onExplanation,
  children,
}: {
  prompt: string;
  explanation: string;
  onPrompt: (value: string) => void;
  onExplanation: (value: string) => void;
  children: React.ReactNode;
}) {
  return (
    <>
      <div className="space-y-1.5">
        <Label htmlFor="quiz-prompt">Question</Label>
        <Textarea
          id="quiz-prompt"
          value={prompt}
          onChange={(event) => onPrompt(event.target.value)}
          rows={4}
          className="font-mono text-[13px]"
        />
      </div>
      {children}
      <div className="space-y-1.5">
        <Label htmlFor="quiz-explanation">Feedback</Label>
        <Textarea
          id="quiz-explanation"
          value={explanation}
          onChange={(event) => onExplanation(event.target.value)}
          rows={3}
        />
      </div>
    </>
  );
}

/** Multiple choice: options and the correct one, edited directly. */
function MultipleChoiceForm({
  initial,
  saving,
  onCancel,
  onSave,
}: {
  initial: QuizQuestionInput;
  saving: boolean;
  onCancel: () => void;
  onSave: (question: QuizQuestionInput) => void;
}) {
  const content = initial.content as Content;
  const [prompt, setPrompt] = useState(text(content, "prompt"));
  const [options, setOptions] = useState<string[]>(
    Array.isArray(content.options) ? (content.options as string[]) : ["", "", "", ""],
  );
  const [correct, setCorrect] = useState(
    typeof content.correct_option_index === "number" ? content.correct_option_index : 0,
  );
  const [explanation, setExplanation] = useState(text(content, "explanation"));

  const filled = options.every((option) => option.trim()) && options.length >= 2;
  const valid = Boolean(prompt.trim() && explanation.trim() && filled && correct < options.length);

  function removeOption(index: number) {
    setOptions(options.filter((_, i) => i !== index));
    if (correct === index) setCorrect(0);
    else if (correct > index) setCorrect(correct - 1);
  }

  return (
    <div className="space-y-4">
      <PromptAndFeedback
        prompt={prompt}
        explanation={explanation}
        onPrompt={setPrompt}
        onExplanation={setExplanation}
      >
        <fieldset className="space-y-2">
          <legend className="mb-1.5 font-medium text-sm">Options</legend>
          {options.map((option, index) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: options have no identity beyond position
            <div key={index} className="flex items-center gap-2">
              <button
                type="button"
                aria-label={`Mark option ${LETTERS[index]} correct`}
                aria-pressed={correct === index}
                onClick={() => setCorrect(index)}
                className={cn(
                  "flex size-7 shrink-0 items-center justify-center rounded-full border font-medium text-xs",
                  correct === index
                    ? "border-emerald-600 bg-emerald-600 text-white"
                    : "border-border text-muted-foreground hover:border-foreground/40",
                )}
              >
                {correct === index ? <Check className="size-3.5" /> : LETTERS[index]}
              </button>
              <Input
                aria-label={`Option ${LETTERS[index]}`}
                value={option}
                onChange={(event) =>
                  setOptions(options.map((o, i) => (i === index ? event.target.value : o)))
                }
              />
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                disabled={options.length <= 2}
                onClick={() => removeOption(index)}
                title="Remove option"
              >
                <X />
                <span className="sr-only">Remove option {LETTERS[index]}</span>
              </Button>
            </div>
          ))}
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={options.length >= MAX_OPTIONS}
            onClick={() => setOptions([...options, ""])}
          >
            <Plus />
            Add option
          </Button>
        </fieldset>
      </PromptAndFeedback>
      <FormActions
        valid={valid}
        saving={saving}
        onCancel={onCancel}
        onSave={() =>
          onSave({
            subtopic_id: initial.subtopic_id,
            question_type: "multiple_choice",
            content: {
              ...content,
              prompt,
              options,
              correct_option_index: correct,
              explanation,
            },
          })
        }
      />
    </div>
  );
}

/**
 * Any other type: prompt and feedback as text, the type's answer fields (code, expected output,
 * tests, blocks, …) as JSON. The server checks them against the type's draft schema on save.
 */
function TypedFieldsForm({
  initial,
  saving,
  onCancel,
  onSave,
}: {
  initial: QuizQuestionInput;
  saving: boolean;
  onCancel: () => void;
  onSave: (question: QuizQuestionInput) => void;
}) {
  const content = initial.content as Content;
  const [prompt, setPrompt] = useState(text(content, "prompt"));
  const [explanation, setExplanation] = useState(text(content, "explanation"));
  const [fields, setFields] = useState(answerFieldsJson(content));

  let parsed: Content | null = null;
  try {
    const value: unknown = JSON.parse(fields);
    parsed = value && typeof value === "object" && !Array.isArray(value) ? (value as Content) : null;
  } catch {
    parsed = null;
  }
  const valid = Boolean(prompt.trim() && parsed);

  return (
    <div className="space-y-4">
      <PromptAndFeedback
        prompt={prompt}
        explanation={explanation}
        onPrompt={setPrompt}
        onExplanation={setExplanation}
      >
        <div className="space-y-1.5">
          <Label htmlFor="quiz-fields">
            {questionTypeLabel(initial.question_type)} answer fields
          </Label>
          <Textarea
            id="quiz-fields"
            value={fields}
            onChange={(event) => setFields(event.target.value)}
            rows={10}
            spellCheck={false}
            aria-invalid={!parsed}
            className="font-mono text-[12.5px] leading-5"
          />
          <p className={cn("text-xs", parsed ? "text-muted-foreground" : "text-destructive")}>
            {parsed
              ? "JSON, checked against the question type when you save."
              : "Not valid JSON: fix it before saving."}
          </p>
        </div>
      </PromptAndFeedback>
      <FormActions
        valid={valid}
        saving={saving}
        onCancel={onCancel}
        onSave={() =>
          onSave({
            subtopic_id: initial.subtopic_id,
            question_type: initial.question_type,
            content: { ...parsed, prompt, explanation },
          })
        }
      />
    </div>
  );
}

function QuestionForm(props: {
  initial: QuizQuestionInput;
  saving: boolean;
  onCancel: () => void;
  onSave: (question: QuizQuestionInput) => void;
}) {
  return props.initial.question_type === "multiple_choice" ? (
    <MultipleChoiceForm {...props} />
  ) : (
    <TypedFieldsForm {...props} />
  );
}

/** A question as the professor reads it: prompt, the type's answer key, the feedback. */
export function QuestionView({ question, number }: { question: QuizQuestion; number: number }) {
  const content = question.content as Content;
  const typeUI = questionUI({ ...question, content });
  const stimulus = asStimulus(content.stimulus);
  const code = text(content, "code");
  const reference = text(content, "reference_solution");
  return (
    <div className="space-y-3">
      <div className="flex gap-3">
        <span className="pt-0.5 font-medium text-muted-foreground text-sm tabular-nums">
          {number}.
        </span>
        <div className="min-w-0 flex-1 space-y-2">
          <Badge variant="outline" className="rounded-full font-normal text-[11px]">
            {typeUI?.label ?? questionTypeLabel(question.question_type)}
          </Badge>
          <PromptText text={question.prompt} className="text-sm" />
        </div>
      </div>
      <div className="space-y-3 pl-7">
        {stimulus ? <StimulusRenderer stimulus={stimulus} /> : null}
        {code && typeUI?.showsCode ? <QuestionCode code={code} /> : null}
        {typeUI ? <typeUI.ReviewContent content={content} /> : null}
        {reference && typeUI?.showReferenceSolution ? (
          <pre className="overflow-x-auto rounded-md border border-border/70 bg-muted/30 p-3 font-mono text-[12.5px] leading-5">
            {reference}
          </pre>
        ) : null}
      </div>
      <div className="ml-7 border-border/70 border-l-2 pl-3 text-muted-foreground text-sm">
        <PromptText text={question.explanation} />
      </div>
    </div>
  );
}

function QuestionItem({
  quizId,
  question,
  number,
}: {
  quizId: number;
  question: QuizQuestion;
  number: number;
}) {
  const [editing, setEditing] = useState(false);
  const update = useUpdateQuizQuestion();
  const remove = useDeleteQuizQuestion();

  async function save(input: QuizQuestionInput) {
    try {
      await update.mutateAsync({ quizId, questionId: question.id, question: input });
      setEditing(false);
      toast.success("Question saved");
    } catch (error) {
      toast.error("Could not save the question", { description: errorText(error) });
    }
  }

  async function destroy() {
    try {
      await remove.mutateAsync({ quizId, questionId: question.id });
      toast.success("Question deleted");
    } catch (error) {
      toast.error("Could not delete the question", { description: errorText(error) });
    }
  }

  return (
    <li className="group rounded-lg border border-border/70 bg-card p-4">
      {editing ? (
        <QuestionForm
          initial={{
            subtopic_id: question.subtopic_id,
            question_type: question.question_type,
            content: question.content,
          }}
          saving={update.isPending}
          onCancel={() => setEditing(false)}
          onSave={(input) => void save(input)}
        />
      ) : (
        <div className="flex gap-3">
          <div className="min-w-0 flex-1">
            <QuestionView question={question} number={number} />
          </div>
          <div className="flex shrink-0 flex-col gap-1 opacity-70 transition-opacity group-hover:opacity-100">
            <Button variant="ghost" size="icon-sm" title="Edit" onClick={() => setEditing(true)}>
              <Pencil />
              <span className="sr-only">Edit question {number}</span>
            </Button>
            <Button
              variant="ghost"
              size="icon-sm"
              title="Delete"
              className="hover:text-destructive"
              disabled={remove.isPending}
              onClick={() => void destroy()}
            >
              <Trash2 />
              <span className="sr-only">Delete question {number}</span>
            </Button>
          </div>
        </div>
      )}
    </li>
  );
}

function SubtopicQuestions({
  quiz,
  subtopic,
}: {
  quiz: QuizDetail;
  subtopic: QuizDetail["topics"][number]["subtopics"][number];
}) {
  const [adding, setAdding] = useState(false);
  const add = useAddQuizQuestion();
  const questions = quiz.questions.filter((question) => question.subtopic_id === subtopic.id);

  async function save(input: QuizQuestionInput) {
    try {
      await add.mutateAsync({ quizId: quiz.id, question: input });
      setAdding(false);
      toast.success("Question added");
    } catch (error) {
      toast.error("Could not add the question", { description: errorText(error) });
    }
  }

  return (
    <section className="space-y-2">
      <div className="flex items-baseline justify-between gap-3">
        <h3 className="font-medium text-sm">
          {subtopic.name}
          <span className="ml-2 font-normal text-muted-foreground text-xs">
            {questions.length === 1 ? "1 question" : `${questions.length} questions`}
          </span>
        </h3>
        {adding ? null : (
          <Button variant="ghost" size="sm" onClick={() => setAdding(true)}>
            <Plus />
            Add question
          </Button>
        )}
      </div>
      {questions.length === 0 && !adding ? (
        <p className="rounded-lg border border-dashed px-4 py-3 text-muted-foreground text-sm">
          No questions on this subtopic.
        </p>
      ) : null}
      <ol className="space-y-2">
        {questions.map((question, index) => (
          <QuestionItem key={question.id} quizId={quiz.id} question={question} number={index + 1} />
        ))}
        {adding ? (
          <li className="rounded-lg border border-primary/40 bg-card p-4">
            <QuestionForm
              initial={{
                subtopic_id: subtopic.id,
                question_type: "multiple_choice",
                content: {},
              }}
              saving={add.isPending}
              onCancel={() => setAdding(false)}
              onSave={(input) => void save(input)}
            />
          </li>
        ) : null}
      </ol>
    </section>
  );
}

function QuizDetailsCard({ quiz }: { quiz: QuizDetail }) {
  const update = useUpdateQuiz();
  const [title, setTitle] = useState(quiz.title);
  const [description, setDescription] = useState(quiz.description ?? "");
  useEffect(() => {
    setTitle(quiz.title);
    setDescription(quiz.description ?? "");
  }, [quiz.title, quiz.description]);
  const dirty = title !== quiz.title || description !== (quiz.description ?? "");

  async function save() {
    try {
      await update.mutateAsync({ quizId: quiz.id, body: { title, description } });
      toast.success("Quiz saved");
    } catch (error) {
      toast.error("Could not save the quiz", { description: errorText(error) });
    }
  }

  return (
    <Card className="border-border/70">
      <CardContent className="grid gap-4 md:grid-cols-[1fr_2fr_auto] md:items-end">
        <div className="space-y-1.5">
          <Label htmlFor="quiz-title">Title</Label>
          <Input id="quiz-title" value={title} onChange={(event) => setTitle(event.target.value)} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="quiz-description">Description</Label>
          <Input
            id="quiz-description"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
        </div>
        <Button disabled={!dirty || !title.trim() || update.isPending} onClick={() => void save()}>
          {update.isPending ? "Saving…" : "Save"}
        </Button>
      </CardContent>
    </Card>
  );
}

export function QuizEditorScreen({ quizId }: { quizId: number }) {
  const router = useRouter();
  const courseId = useCourseId();
  const path = useCoursePath();
  const quiz = useQuiz(quizId);
  const setPublished = useSetQuizPublished();
  const [deleting, setDeleting] = useState(false);

  if (quiz.isPending) return <TableSkeleton rows={6} />;
  if (quiz.isError) return <QueryError error={quiz.error} />;
  const data = quiz.data;
  const published = data.status === "published";

  async function togglePublished() {
    try {
      await setPublished.mutateAsync({ quizId, published: !published });
      toast.success(published ? "Quiz unpublished" : "Quiz published");
    } catch (error) {
      toast.error(published ? "Could not unpublish" : "Could not publish", {
        description: errorText(error),
      });
    }
  }

  return (
    <>
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 text-muted-foreground">
          <Link href={path("/quizzes")}>
            <ArrowLeft />
            Quizzes
          </Link>
        </Button>
      </div>
      <PageHeader
        title={data.title}
        summary={`${data.curriculum_label} · ${data.question_count} questions across ${data.subtopic_count} subtopics`}
        showTaxonomySelector={false}
        actions={
          <>
            <QuizStatusBadge status={data.status} />
            {published ? (
              <Button asChild variant="outline" size="sm">
                <Link href={`/students/quiz/${courseId}/${quizId}` as Route} target="_blank">
                  <ExternalLink />
                  Student view
                </Link>
              </Button>
            ) : null}
            <Button
              size="sm"
              variant={published ? "outline" : "default"}
              disabled={setPublished.isPending}
              onClick={() => void togglePublished()}
            >
              {published ? <EyeOff /> : <Eye />}
              {published ? "Unpublish" : "Publish"}
            </Button>
            <Button
              size="sm"
              variant="ghost"
              className="text-muted-foreground hover:text-destructive"
              onClick={() => setDeleting(true)}
            >
              <Trash2 />
              Delete
            </Button>
          </>
        }
      />

      <QuizDetailsCard quiz={data} />

      <div className="space-y-8">
        {data.topics.map((topic, index) => (
          <section key={topic.id} className="space-y-4">
            <h2 className="border-border/70 border-b pb-2 font-heading font-semibold text-base">
              <span className="mr-2 text-muted-foreground tabular-nums">{index + 1}</span>
              {topic.name}
            </h2>
            <div className="space-y-6">
              {topic.subtopics.map((subtopic) => (
                <SubtopicQuestions key={subtopic.id} quiz={data} subtopic={subtopic} />
              ))}
            </div>
          </section>
        ))}
      </div>

      <DeleteQuizDialog
        quiz={deleting ? data : null}
        onOpenChange={setDeleting}
        onDeleted={() => router.push(path("/quizzes"))}
      />
    </>
  );
}

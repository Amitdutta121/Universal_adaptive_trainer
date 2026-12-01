/**
 * Static quizzes (ADR-084): the professor's Quizzes pages and the anonymous student quiz link.
 * Kept beside `queries.ts` rather than inside it; the keys all start with "quizzes".
 */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, unwrap } from "./client";
import type { Schemas } from "./types";

export type QuizDetail = Schemas["QuizDetailOut"];
export type QuizQuestion = Schemas["QuizQuestionOut"];
export type QuizQuestionInput = Schemas["QuizQuestionIn"];

export const quizKeys = {
  all: ["quizzes"] as const,
  list: () => ["quizzes", "list"] as const,
  detail: (quizId: number) => ["quizzes", "detail", quizId] as const,
  student: {
    course: (courseId: number) => ["quizzes", "student", "course", courseId] as const,
    quiz: (quizId: number) => ["quizzes", "student", "quiz", quizId] as const,
    topic: (quizId: number, topicId: number) =>
      ["quizzes", "student", "topic", quizId, topicId] as const,
  },
};

// -- Professor ---------------------------------------------------------------------------------

export const useQuizzes = () =>
  useQuery({
    queryKey: quizKeys.list(),
    queryFn: () => unwrap(api.GET("/api/quizzes")),
  });

/**
 * One quiz, answer key included. `untilPublished` keeps refetching until it reads published:
 * an approved `publish_quiz` call shows as complete in the chat before the server has run it.
 */
export const useQuiz = (quizId: number, { untilPublished = false } = {}) =>
  useQuery({
    queryKey: quizKeys.detail(quizId),
    refetchInterval: (query) =>
      untilPublished &&
      query.state.data?.status !== "published" &&
      !query.state.error &&
      // ~30 s at most: a quiz unpublished later must not poll from an old chat forever.
      query.state.dataUpdateCount < 20
        ? 1500
        : false,
    queryFn: () =>
      unwrap(api.GET("/api/quizzes/{quiz_id}", { params: { path: { quiz_id: quizId } } })),
  });

function useQuizMutation<TVars>(fn: (vars: TVars) => Promise<unknown>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => client.invalidateQueries({ queryKey: quizKeys.all }),
  });
}

export const useCreateQuiz = () =>
  useQuizMutation((body: Schemas["CreateQuizRequest"]) =>
    unwrap(api.POST("/api/quizzes", { body })),
  );

export const useUpdateQuiz = () =>
  useQuizMutation(({ quizId, body }: { quizId: number; body: Schemas["UpdateQuizRequest"] }) =>
    unwrap(api.PATCH("/api/quizzes/{quiz_id}", { params: { path: { quiz_id: quizId } }, body })),
  );

export const useDeleteQuiz = () =>
  useQuizMutation((quizId: number) =>
    unwrap(api.DELETE("/api/quizzes/{quiz_id}", { params: { path: { quiz_id: quizId } } })),
  );

export const useSetQuizPublished = () =>
  useQuizMutation(({ quizId, published }: { quizId: number; published: boolean }) =>
    published
      ? unwrap(
          api.POST("/api/quizzes/{quiz_id}/publish", { params: { path: { quiz_id: quizId } } }),
        )
      : unwrap(
          api.POST("/api/quizzes/{quiz_id}/unpublish", { params: { path: { quiz_id: quizId } } }),
        ),
  );

export const useAddQuizQuestion = () =>
  useQuizMutation(({ quizId, question }: { quizId: number; question: QuizQuestionInput }) =>
    unwrap(
      api.POST("/api/quizzes/{quiz_id}/questions", {
        params: { path: { quiz_id: quizId } },
        body: { questions: [question] },
      }),
    ),
  );

export const useUpdateQuizQuestion = () =>
  useQuizMutation(
    ({
      quizId,
      questionId,
      question,
    }: {
      quizId: number;
      questionId: number;
      question: QuizQuestionInput;
    }) =>
      unwrap(
        api.PUT("/api/quizzes/{quiz_id}/questions/{quiz_question_id}", {
          params: { path: { quiz_id: quizId, quiz_question_id: questionId } },
          body: question,
        }),
      ),
  );

export const useDeleteQuizQuestion = () =>
  useQuizMutation(({ quizId, questionId }: { quizId: number; questionId: number }) =>
    unwrap(
      api.DELETE("/api/quizzes/{quiz_id}/questions/{quiz_question_id}", {
        params: { path: { quiz_id: quizId, quiz_question_id: questionId } },
      }),
    ),
  );

// -- Student (anonymous) -----------------------------------------------------------------------

export const useStudentQuizList = (courseId: number) =>
  useQuery({
    queryKey: quizKeys.student.course(courseId),
    retry: false,
    queryFn: () =>
      unwrap(
        api.GET("/api/student-quizzes/courses/{course_id}", {
          params: { path: { course_id: courseId } },
        }),
      ),
  });

export const useStudentQuiz = (quizId: number) =>
  useQuery({
    queryKey: quizKeys.student.quiz(quizId),
    retry: false,
    queryFn: () =>
      unwrap(
        api.GET("/api/student-quizzes/{quiz_id}", { params: { path: { quiz_id: quizId } } }),
      ),
  });

export const useStudentQuizTopic = (quizId: number, topicId: number) =>
  useQuery({
    queryKey: quizKeys.student.topic(quizId, topicId),
    retry: false,
    queryFn: () =>
      unwrap(
        api.GET("/api/student-quizzes/{quiz_id}/topics/{topic_id}", {
          params: { path: { quiz_id: quizId, topic_id: topicId } },
        }),
      ),
  });

/** Run the student's Python for a quiz code question: output only, nothing marked or stored. */
export const runQuizCode = (quizId: number, questionId: number, code: string, stdin: string) =>
  unwrap(
    api.POST("/api/student-quizzes/{quiz_id}/questions/{quiz_question_id}/run", {
      params: { path: { quiz_id: quizId, quiz_question_id: questionId } },
      body: { code, stdin },
    }),
  );

export const useAnswerQuizQuestion = () =>
  useMutation({
    mutationFn: ({
      quizId,
      questionId,
      answer,
      studyPhase,
      secondsOnQuestion,
    }: {
      quizId: number;
      questionId: number;
      /** The answer in the form the type's AnswerInput produces (as the adaptive classroom). */
      answer: string;
      /** A study quiz's step: the backend records the answer for the logged-in participant. */
      studyPhase?: "pretest" | "posttest" | "practice" | null;
      /** How long the question was on screen; a study answer stores when it was shown from it. */
      secondsOnQuestion?: number | null;
    }) =>
      unwrap(
        api.POST("/api/student-quizzes/{quiz_id}/questions/{quiz_question_id}/answer", {
          params: { path: { quiz_id: quizId, quiz_question_id: questionId } },
          body: {
            answer,
            study_phase: studyPhase ?? null,
            seconds_on_question: secondsOnQuestion ?? null,
          },
        }),
      ),
  });

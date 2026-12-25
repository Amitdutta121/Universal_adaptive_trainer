/**
 * The learning study's participant accounts (ADR-090, `app/web/routes/api/study.py`). The login
 * is an HTTP-only `atstudy` cookie the browser sends on its own; nothing here stores a token.
 */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { untypedApi } from "./auth";
import { ApiError, api, unwrap } from "./client";
import type { Schemas } from "./types";

// hand-typed until pnpm run api:types is rerun: `display_name` (header mode) is not in schema.d.ts yet.
export type StudyParticipant = Schemas["StudyParticipantOut"] & { display_name?: string | null };
export type StudyStep =
  | "consent"
  | "demographics"
  | "pretest"
  | "practice"
  | "posttest"
  | "survey";
export type StudySignup = Schemas["StudySignupRequest"];
export type StudyLogin = Schemas["StudyLoginRequest"];

export const studyKeys = {
  me: (courseId: number) => ["study", courseId, "me"] as const,
  mine: ["study", "mine"] as const,
};

const path = (courseId: number) => ({ params: { path: { course_id: courseId } } });

/** The logged-in participant, or `null` when this browser is not logged in to the study. */
export const useStudyParticipant = (courseId: number | null) =>
  useQuery({
    queryKey: studyKeys.me(courseId ?? 0),
    enabled: courseId !== null,
    retry: false,
    queryFn: async (): Promise<StudyParticipant | null> => {
      try {
        return await unwrap(api.GET("/api/study/{course_id}/me", path(courseId ?? 0)));
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
  });

/** A mutation whose result is the participant (or `null`), written straight into the cache. */
function useParticipantMutation<TVars>(
  courseId: number,
  fn: (vars: TVars) => Promise<StudyParticipant | null>,
) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (participant) => {
      client.setQueryData(studyKeys.me(courseId), participant);
      // The student home shows this participant's progress from the joined list.
      return client.invalidateQueries({ queryKey: studyKeys.mine });
    },
  });
}

export const useStudySignup = (courseId: number) =>
  useParticipantMutation(courseId, (body: StudySignup) =>
    unwrap(api.POST("/api/study/{course_id}/signup", { ...path(courseId), body })),
  );

export const useStudyLogin = (courseId: number) =>
  useParticipantMutation(courseId, (body: StudyLogin) =>
    unwrap(api.POST("/api/study/{course_id}/login", { ...path(courseId), body })),
  );

export const useStudyLogout = (courseId: number) =>
  useParticipantMutation(courseId, async (_: undefined) => {
    await unwrap(api.POST("/api/study/{course_id}/logout", path(courseId)));
    return null;
  });

export const useStudyStep = (courseId: number) =>
  useParticipantMutation(courseId, ({ step, done }: { step: StudyStep; done: boolean }) =>
    unwrap(
      api.PUT("/api/study/{course_id}/steps/{step}", {
        params: { path: { course_id: courseId, step } },
        body: { done },
      }),
    ),
  );

/** Emails a reset link if the address has an account in this study; succeeds either way. */
export const useStudyForgotPassword = (courseId: number) =>
  useMutation({
    mutationFn: async (email: string) => {
      await unwrap(
        api.POST("/api/study/{course_id}/password/forgot", { ...path(courseId), body: { email } }),
      );
    },
  });

/** Sets a new password from the emailed link; the participant comes back logged in. */
export const useStudyResetPassword = (courseId: number) =>
  useParticipantMutation(courseId, (body: { token: string; password: string }) =>
    unwrap(api.POST("/api/study/{course_id}/password/reset", { ...path(courseId), body })),
  );

/** The classroom learner the adaptive arm trains as; the backend enrols it on first call. */
export const fetchStudyLearner = (courseId: number) =>
  unwrap(api.POST("/api/study/{course_id}/learner", path(courseId)));

// -- Header mode (Keycloak gateway): no study accounts, the gateway identity joins directly. ------

// hand-typed until pnpm run api:types is rerun
export type StudyMembership = { course_id: number; participant: StudyParticipant };

/** The studies the signed-in gateway user has joined. Header mode only. */
export const useStudyMine = (enabled: boolean) =>
  useQuery({
    queryKey: studyKeys.mine,
    enabled,
    retry: false,
    queryFn: () => unwrap(untypedApi.GET<StudyMembership[]>("/api/study/mine")),
  });

/** Joins a study as the gateway user (idempotent); the participant goes straight into the cache. */
export function useStudyJoin() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (courseId: number) =>
      unwrap(untypedApi.POST<StudyParticipant>("/api/study/{course_id}/join", path(courseId))),
    onSuccess: (participant, courseId) => {
      client.setQueryData(studyKeys.me(courseId), participant);
      return client.invalidateQueries({ queryKey: studyKeys.mine });
    },
  });
}

/** Sets the participant's display name in one study. Header mode only. */
export function useStudyProfile() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ courseId, displayName }: { courseId: number; displayName: string }) =>
      unwrap(
        untypedApi.PUT<StudyParticipant>("/api/study/{course_id}/profile", {
          ...path(courseId),
          body: { display_name: displayName },
        }),
      ),
    onSuccess: (participant, { courseId }) => {
      client.setQueryData(studyKeys.me(courseId), participant);
      return client.invalidateQueries({ queryKey: studyKeys.mine });
    },
  });
}

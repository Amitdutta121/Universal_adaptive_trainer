"use client";

/**
 * What the study keeps in this browser now that the participant's record lives on the server
 * (ADR-090): which participant the browser's quiz answers and classroom learner belong to, so a
 * different participant logging in on a shared computer starts clean.
 */

import { clearLearnerIdentity } from "../join/learner-identity";

export const LOOKS_LIKE_EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Which study the browser's current classroom learner belongs to, for the session screen. */
const ACTIVE_LEARNER_KEY = "adaptive-trainer:study:active-learner";
/** The participant code whose state this browser holds, per course. */
const ownerKey = (courseId: number) => `adaptive-trainer:study:owner:${courseId}`;
/** The pre-accounts record (browser-only participant), dropped on sight. */
const legacyKey = (courseId: number) => `adaptive-trainer:study:v1:${courseId}`;
/** Matches `quiz-progress.ts`. */
const quizKey = (quizId: number) => `quiz-progress:v3:${quizId}`;

function storage(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

/** The study course whose participant is this classroom student, or `null`. */
export function studyCourseForStudent(studentId: number | undefined): number | null {
  if (studentId === undefined) return null;
  try {
    const raw = storage()?.getItem(ACTIVE_LEARNER_KEY);
    const parsed = raw ? (JSON.parse(raw) as { courseId?: unknown; studentId?: unknown }) : null;
    return parsed && parsed.studentId === studentId && typeof parsed.courseId === "number"
      ? parsed.courseId
      : null;
  } catch {
    return null;
  }
}

export function markActiveLearner(courseId: number, studentId: number) {
  try {
    storage()?.setItem(ACTIVE_LEARNER_KEY, JSON.stringify({ courseId, studentId }));
  } catch {
    // Blocked storage: the session screen falls back to the plain classroom links.
  }
}

/** Forget every participant-specific thing this browser holds for the study. */
export function clearStudyBrowser(courseId: number, quizIds: number[]) {
  const store = storage();
  if (!store) return;
  try {
    for (const quizId of quizIds) {
      store.removeItem(quizKey(quizId));
      store.removeItem(`quiz-level:${quizId}`);
      store.removeItem(`quiz-level-pref:${quizId}`);
      for (const level of ["easy", "medium", "hard"]) {
        store.removeItem(`${quizKey(quizId)}:${level}`);
        store.removeItem(`quiz-slot-levels:${quizId}:${level}`);
      }
    }
    store.removeItem(ACTIVE_LEARNER_KEY);
    store.removeItem(ownerKey(courseId));
    store.removeItem(legacyKey(courseId));
  } catch {
    // Nothing to clear when storage is blocked.
  }
  clearLearnerIdentity();
}

/** Called once a participant is known: a different one than last time starts from a clean slate. */
export function claimStudyBrowser(courseId: number, code: string, quizIds: number[]) {
  const store = storage();
  if (!store) return;
  let owner: string | null = null;
  try {
    owner = store.getItem(ownerKey(courseId));
  } catch {
    return;
  }
  if (owner === code) return;
  clearStudyBrowser(courseId, quizIds);
  try {
    store.setItem(ownerKey(courseId), code);
  } catch {
    // Blocked storage: nothing persists anyway.
  }
}

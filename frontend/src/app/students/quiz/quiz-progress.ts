"use client";

/**
 * A student's progress through one quiz, kept in this browser (ADR-084: the quiz link is
 * anonymous, so there is no learner on the server to keep it for). Answers are still marked
 * by the server; this only remembers what was answered so the topics page can show scores and
 * a finished topic can be reviewed or retaken.
 */

import { useCallback, useEffect, useState } from "react";

/** The server's mark for one answer, plus what the student submitted. */
export type StoredAnswer = {
  /** As the type's AnswerInput produced it, so the type's review can mark the student's pick. */
  answer: string;
  score: number;
  correct: boolean;
  passed_tests?: number | null;
  total_tests?: number | null;
  detail?: string | null;
  /** How many times this question was checked; a code-completion question can be retried. */
  attempts?: number;
  explanation: string;
  /** The question's full content, answer key included, as returned once answered. */
  content: Record<string, unknown>;
};

export type TopicProgress = {
  /** By quiz question id. */
  answers: Record<string, StoredAnswer>;
  total: number;
  completed: boolean;
};

export type QuizProgress = Record<string, TopicProgress>;

/** A question level of a levelled quiz (ADR-093). */
export type Level = "easy" | "medium" | "hard";
export const LEVELS: readonly Level[] = ["easy", "medium", "hard"];

/**
 * Keyed by topic id; `v3` since answers are stored per question type, not as an MCQ index. A
 * levelled quiz keeps one run per level, so switching level starts that level's own progress.
 */
export const progressKey = (quizId: number, level?: Level | null) =>
  level ? `quiz-progress:v3:${quizId}:${level}` : `quiz-progress:v3:${quizId}`;
export const levelKey = (quizId: number) => `quiz-level:${quizId}`;
function writeRaw(storageKey: string, value: string) {
  try {
    window.localStorage.setItem(storageKey, value);
  } catch {
    // Private mode or blocked storage: the choice lasts for this page only.
  }
}

function read(storageKey: string): QuizProgress {
  try {
    const raw = window.localStorage.getItem(storageKey);
    const parsed = raw ? JSON.parse(raw) : {};
    return parsed && typeof parsed === "object" ? (parsed as QuizProgress) : {};
  } catch {
    return {};
  }
}

function write(storageKey: string, progress: QuizProgress) {
  try {
    window.localStorage.setItem(storageKey, JSON.stringify(progress));
  } catch {
    // Private mode or blocked storage: progress lasts for this page only.
  }
}

export function correctCount(entry: TopicProgress | undefined): number {
  return entry ? Object.values(entry.answers).filter((a) => a.correct).length : 0;
}

/** Scores over the topics this browser finished. */
export function summarise(progress: QuizProgress) {
  const done = Object.values(progress).filter((entry) => entry.completed && entry.total > 0);
  const correct = done.reduce((sum, entry) => sum + correctCount(entry), 0);
  const answered = done.reduce((sum, entry) => sum + entry.total, 0);
  const average = done.length
    ? Math.round(
        (done.reduce((sum, entry) => sum + correctCount(entry) / entry.total, 0) / done.length) *
          100,
      )
    : null;
  return { completed: done.length, correct, answered, average };
}

/** Read once on the client (never during server render), then keep in step with writes. */
export function useQuizProgress(quizId: number, level?: Level | null) {
  const storageKey = progressKey(quizId, level);
  const [progress, setProgress] = useState<QuizProgress>({});
  // Which key `progress` was read from: not loaded until it is this key's.
  const [loadedKey, setLoadedKey] = useState<string | null>(null);

  useEffect(() => {
    setProgress(read(storageKey));
    setLoadedKey(storageKey);
  }, [storageKey]);

  const update = useCallback(
    (change: (current: QuizProgress) => QuizProgress) => {
      const next = change(read(storageKey));
      write(storageKey, next);
      setProgress(next);
    },
    [storageKey],
  );

  const recordAnswer = useCallback(
    (topicId: number, total: number, questionId: number, answer: StoredAnswer) =>
      update((current) => {
        const entry = current[topicId] ?? { answers: {}, total, completed: false };
        const answers = { ...entry.answers, [questionId]: answer };
        const completed = Object.keys(answers).length >= total;
        return { ...current, [topicId]: { answers, total, completed } };
      }),
    [update],
  );

  const reset = useCallback(
    (topicId: number) =>
      update((current) => {
        const { [topicId]: _removed, ...rest } = current;
        return rest;
      }),
    [update],
  );

  /** Forget every topic in this run. */
  const clear = useCallback(() => update(() => ({})), [update]);

  return { progress, loaded: loadedKey === storageKey, recordAnswer, reset, clear };
}

export function isLevel(value: unknown): value is Level {
  return typeof value === "string" && (LEVELS as readonly string[]).includes(value);
}

/** The level last chosen on a levelled quiz (ADR-093): auto mode and the study use it. */
export function useQuizLevel(quizId: number) {
  const [level, setLevelState] = useState<Level>("medium");

  useEffect(() => {
    let stored: string | null = null;
    try {
      stored = window.localStorage.getItem(levelKey(quizId));
    } catch {
      stored = null;
    }
    setLevelState(isLevel(stored) ? stored : "medium");
  }, [quizId]);

  const setLevel = useCallback(
    (next: Level) => {
      writeRaw(levelKey(quizId), next);
      setLevelState(next);
    },
    [quizId],
  );

  return { level, setLevel };
}

const preferenceKey = (quizId: number) => `quiz-level-pref:${quizId}`;

/**
 * A fixed level for every topic, or `null` to ask on each Learn. Chosen on the quiz page;
 * with a level set, Learn goes straight to that level instead of opening the picker.
 */
export function useLevelPreference(quizId: number) {
  const [preference, setPreferenceState] = useState<Level | null>(null);

  useEffect(() => {
    let stored: string | null = null;
    try {
      stored = window.localStorage.getItem(preferenceKey(quizId));
    } catch {
      stored = null;
    }
    setPreferenceState(isLevel(stored) ? stored : null);
  }, [quizId]);

  const setPreference = useCallback(
    (next: Level | null) => {
      try {
        if (next) window.localStorage.setItem(preferenceKey(quizId), next);
        else window.localStorage.removeItem(preferenceKey(quizId));
      } catch {
        // Blocked storage: the choice lasts for this page only.
      }
      setPreferenceState(next);
    },
    [quizId],
  );

  return { preference, setPreference };
}

/** Every level's progress through a levelled quiz, for the level picker. */
export function useLevelProgress(quizId: number) {
  const [all, setAll] = useState<Record<Level, QuizProgress>>({ easy: {}, medium: {}, hard: {} });
  const reload = useCallback(
    () =>
      setAll({
        easy: read(progressKey(quizId, "easy")),
        medium: read(progressKey(quizId, "medium")),
        hard: read(progressKey(quizId, "hard")),
      }),
    [quizId],
  );
  useEffect(reload, [reload]);
  return { levelProgress: all, reload };
}

/** Forget this browser's answers to the quiz, at every level. */
export function clearQuizProgress(quizId: number) {
  for (const key of [progressKey(quizId), ...LEVELS.map((level) => progressKey(quizId, level))]) {
    try {
      window.localStorage.removeItem(key);
    } catch {
      // Blocked storage: nothing was kept.
    }
  }
}

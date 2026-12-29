/**
 * The RQ1 learning study, per course: which published quizzes are the pre-test, post-test and
 * the static-practice arm, which classroom link is the adaptive arm, and where the Qualtrics
 * consent form and learning survey live.
 *
 * Quiz ids are the dev database's (created for course 27, "Intro to Python Programming").
 * The Qualtrics links are deployment config, read from `NEXT_PUBLIC_STUDY_CONSENT_URL`,
 * `NEXT_PUBLIC_STUDY_DEMOGRAPHICS_URL` and `NEXT_PUBLIC_STUDY_SURVEY_URL` (see
 * `frontend/.env.example`).
 */

export type StudyArm = "adaptive" | "static";

export type StudyConfig = {
  pretestQuizId: number;
  posttestQuizId: number;
  /** The static-practice arm: a published quiz on the course's quiz link. */
  staticQuizId: number;
  /** The adaptive arm: the course syllabus's classroom link. */
  adaptiveHref: string;
  /** The Qualtrics consent survey (`NEXT_PUBLIC_STUDY_CONSENT_URL`, else the IRB 2501525-1 form). */
  consentUrl: string;
  /** The Qualtrics Demographic Survey (`NEXT_PUBLIC_STUDY_DEMOGRAPHICS_URL`, else the 2501525-1 form). */
  demographicsUrl: string;
  /** The Qualtrics Learning Survey (`NEXT_PUBLIC_STUDY_SURVEY_URL`, else the 2501525-1 form). */
  surveyUrl: string;
};

/**
 * IRB 2501525-1 consent form (Qualtrics project "2501525-1 Consent Form - Universal Adaptive
 * Tutor"). It reads `pid`, `course` and `ret` as embedded data; "I agree" redirects to `ret`.
 */
const DEFAULT_CONSENT_URL = "https://unr.az1.qualtrics.com/jfe/form/SV_dmwD8jCEPJtdM1M";
const CONSENT_URL = process.env.NEXT_PUBLIC_STUDY_CONSENT_URL || DEFAULT_CONSENT_URL;
/** IRB 2501525-1 Demographic Survey; same embedded data, always redirects to `ret` on submit. */
const DEFAULT_DEMOGRAPHICS_URL = "https://unr.az1.qualtrics.com/jfe/form/SV_6WlhM1MwbzZM5Jc";
const DEMOGRAPHICS_URL = process.env.NEXT_PUBLIC_STUDY_DEMOGRAPHICS_URL || DEFAULT_DEMOGRAPHICS_URL;
/** IRB 2501525-1 Learning Survey; same embedded data, always redirects to `ret` on submit. */
const DEFAULT_SURVEY_URL = "https://unr.az1.qualtrics.com/jfe/form/SV_5tesKOa8s82RCzI";
const SURVEY_URL = process.env.NEXT_PUBLIC_STUDY_SURVEY_URL || DEFAULT_SURVEY_URL;

const STUDIES: Record<number, StudyConfig> = {
  27: {
    pretestQuizId: 10,
    posttestQuizId: 11,
    staticQuizId: 9,
    adaptiveHref: "/students/join?taxonomy=29",
    consentUrl: CONSENT_URL,
    demographicsUrl: DEMOGRAPHICS_URL,
    surveyUrl: SURVEY_URL,
  },
};

/** What a participant does, in order; `step` is the key the account records it under. */
export const STUDY_OUTLINE: { step: string; title: string; description?: string }[] = [
  { step: "consent", title: "Consent", description: "Read about the study and agree to take part." },
  { step: "demographics", title: "Demographic survey" },
  { step: "pretest", title: "Pre-test" },
  { step: "practice", title: "Practice", description: "Practise Python on each topic." },
  { step: "posttest", title: "Post-test" },
  { step: "survey", title: "Learning survey" },
];

export function studyFor(courseId: number): StudyConfig | null {
  return STUDIES[courseId] ?? null;
}

/** The course ids that run a study, for the student home's list. */
export function studyCourseIds(): number[] {
  return Object.keys(STUDIES).map(Number);
}

/** The study's quiz ids, whose browser-kept answers belong to the logged-in participant. */
export function studyQuizIds(study: StudyConfig): number[] {
  return [study.pretestQuizId, study.posttestQuizId, study.staticQuizId];
}

export type StudyPhase = "pretest" | "posttest" | "practice";

/** The study step a quiz serves, or `null` for a quiz outside the course's study. */
export function studyPhase(courseId: number, quizId: number): StudyPhase | null {
  const study = studyFor(courseId);
  if (!study) return null;
  if (quizId === study.pretestQuizId) return "pretest";
  if (quizId === study.posttestQuizId) return "posttest";
  if (quizId === study.staticQuizId) return "practice";
  return null;
}

/** The pre-test and post-test measure learning: the server marks them but never shows the mark. */
export function marksHidden(courseId: number, quizId: number): boolean {
  const phase = studyPhase(courseId, quizId);
  return phase === "pretest" || phase === "posttest";
}

/** True when the quiz is one of the course study's quizzes, so its page links back to the study. */
export function isStudyQuiz(courseId: number, quizId: number): boolean {
  const study = studyFor(courseId);
  return (
    study !== null &&
    [study.pretestQuizId, study.posttestQuizId, study.staticQuizId].includes(quizId)
  );
}

/**
 * A Qualtrics link carrying the participant id and course, so the response can be joined to the
 * participant's quiz data. Qualtrics reads them as embedded data (`pid`, `course`) when the
 * survey flow declares those fields. `ret` is this study page with `?completed=<step>`, so the
 * survey's end-of-survey redirect can be `${e://Field/ret}` on any deployment origin.
 */
export function qualtricsHref(
  base: string,
  participantId: string,
  courseId: number,
  step: "consent" | "demographics" | "survey",
  origin: string,
): string {
  const url = new URL(base);
  url.searchParams.set("pid", participantId);
  url.searchParams.set("course", String(courseId));
  url.searchParams.set("ret", `${origin}/students/study/${courseId}?completed=${step}`);
  return url.toString();
}

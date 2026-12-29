/**
 * The professor-facing navigation.
 *
 * Single source of truth on this side: the sidebar and the dashboard cards both
 * read this list, so a section cannot appear in one place and be missing from
 * another.
 *
 * `review` is a distinct route because it is a screen of its own in the React
 * console, even though its data hangs off the questions API. The generate
 * screens are not in the nav: they open from cards at the top of Questions.
 *
 * Every `path` is relative to the open course: the sidebar and dashboard turn
 * `/books` into `/courses/{id}/books` with `coursePath` (`lib/course.ts`).
 */

import {
  BookOpen,
  ClipboardCheck,
  ClipboardList,
  GraduationCap,
  Grid3x3,
  ListChecks,
  type LucideIcon,
  Network,
  Presentation,
  Scale,
  Table2,
  Users,
} from "lucide-react";

/** A sidebar-only sub-link, nested under a `NavSection` that has more than one screen. */
export interface NavChild {
  key: string;
  label: string;
  /** Relative to the open course. */
  path: string;
}

export interface NavSection {
  key: string;
  label: string;
  /** Relative to the open course, e.g. `/books`. */
  path: string;
  summary: string;
  icon: LucideIcon;
  /**
   * Sub-screens under one nav item, rendered as a collapsible group in the
   * sidebar. Dashboard cards (`app/page.tsx`) read only `label`/`path`/
   * `summary`/`icon`, so a section keeps a working dashboard card whether or
   * not it has children.
   */
  children?: readonly NavChild[];
}

export const NAV_SECTIONS: readonly NavSection[] = [
  {
    key: "books",
    label: "Contents",
    path: "/books",
    summary:
      "The course's books and lecture videos: upload more, filter by type, and inspect what was extracted from each.",
    icon: BookOpen,
  },
  {
    key: "curriculum",
    label: "Syllabus",
    path: "/curriculum",
    summary:
      "Build a Topic → Subtopic syllabus, or import one you already have. Every page follows the syllabus chosen at the top right.",
    icon: Network,
  },
  {
    key: "questions",
    label: "Questions",
    path: "/questions",
    summary: "Generate, validate and review assessment questions.",
    icon: ListChecks,
  },
  {
    key: "tutorials",
    label: "Tutorials",
    path: "/tutorials",
    summary:
      "How tutorials teach in this course.",
    icon: Presentation,
  },
  {
    key: "review",
    label: "Review Queue",
    path: "/review",
    summary:
      "Review the questions for better alignment.",
    icon: ClipboardCheck,
  },
  {
    key: "judges",
    label: "Judges",
    path: "/judges",
    summary: "The difficulty judge, the topic-alignment judge, and this taxonomy's custom rules.",
    icon: Scale,
  },
  {
    key: "coverage",
    label: "Coverage",
    path: "/coverage",
    summary: "Whether the approved questions cover every subtopic at every difficulty.",
    icon: Grid3x3,
  },
  {
    key: "classrooms",
    label: "Classrooms",
    path: "/students",
    summary: "Generate joinable adaptive-training classrooms from frozen question sets.",
    icon: GraduationCap,
  },
  {
    key: "roster",
    label: "Roster",
    path: "/students/roster",
    summary: "Enrolled learners' progress: score trends, BKT topic mastery, and subtopic weakness.",
    icon: Users,
  },
  {
    key: "students",
    label: "Students",
    path: "/students/list",
    summary:
      "Every enrolled learner in one filterable table: score, answered count, and last activity.",
    icon: Table2,
  },
  {
    key: "quizzes",
    label: "Quizzes",
    path: "/quizzes",
    summary:
      "Static quizzes on the approved syllabus: fixed questions and feedback, on a student link of their own.",
    icon: ClipboardList,
  },
] as const;

export const SECTIONS_BY_KEY: Record<string, NavSection> = Object.fromEntries(
  NAV_SECTIONS.map((section) => [section.key, section]),
);

/**
 * The student classroom: no account, its own light-only shell (`StudentChrome`), so
 * both the chrome and the theme provider branch on it.
 */
export const isStudentPath = (pathname: string) =>
  pathname === "/students" ||
  pathname.startsWith("/students/profile") ||
  pathname.startsWith("/students/join") ||
  pathname.startsWith("/students/quiz") ||
  pathname.startsWith("/students/study");

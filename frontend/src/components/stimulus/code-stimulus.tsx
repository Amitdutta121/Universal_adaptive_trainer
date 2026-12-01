import { QuestionCode } from "@/components/question-code";

const LANGUAGE_LABELS: Record<string, string> = {
  python: "Python",
  pseudocode: "Pseudocode",
  c: "C",
  cpp: "C++",
  java: "Java",
  javascript: "JavaScript",
  sql: "SQL",
};

/** The display name of a code language id ("cpp" -> "C++"); unknown ids are shown as given. */
export function codeLanguageLabel(language: string | null | undefined): string {
  const id = (language ?? "").trim().toLowerCase();
  if (!id) return "Code";
  return LANGUAGE_LABELS[id] ?? language ?? "Code";
}

/** A code stimulus: the listing the student reads, headed by its language. */
export function CodeStimulus({
  source,
  language,
  className,
}: {
  source: string;
  language?: string | null;
  className?: string;
}) {
  return <QuestionCode code={source} label={codeLanguageLabel(language)} className={className} />;
}

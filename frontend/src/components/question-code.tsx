import { PythonCodeView } from "@/components/python-code";
import { cn } from "@/lib/utils";

/**
 * The code a question gives the student to read (output prediction, code completion,
 * debugging). One component for the student session and the instructor review page, so the
 * professor reviews the snippet exactly as students see it.
 */
export function QuestionCode({
  code,
  label = "Code",
  className,
}: {
  code: string;
  /** The heading over the listing: its language ("Python", "Pseudocode"). */
  label?: string;
  className?: string;
}) {
  return (
    <figure
      className={cn(
        "overflow-hidden rounded-[1rem] border border-slate-900/85 bg-slate-950",
        className,
      )}
      data-testid="question-code"
    >
      <figcaption className="border-slate-800 border-b px-4 py-2 font-medium text-[11px] text-slate-400 uppercase tracking-[0.18em]">
        {label}
      </figcaption>
      <PythonCodeView code={code} python={label === "Code" || label === "Python"} />
    </figure>
  );
}

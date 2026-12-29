"use client";

import { AlertCircle, CheckCircle2, CircleSlash, ExternalLink } from "lucide-react";
import { useState } from "react";
import { CourseLink } from "@/components/course-link";
import type { MetricResult, QuestionCheck, QuestionDetail, ReviewOut } from "../review-types";
import { DIFFICULTY_LABEL } from "../review-types";
import { ReviewChip, statusTone } from "./review-primitives";

function SeeMore({ open, onToggle }: { open: boolean; onToggle: () => void }) {
  return (
    <button
      type="button"
      aria-expanded={open}
      className="text-[var(--review-accent)] text-xs underline-offset-2 hover:underline"
      onClick={onToggle}
    >
      {open ? "Show less" : "See more"}
    </button>
  );
}

/** The recorded validation checks, listed under the answer check when expanded. */
function CheckList({ checks }: { checks: QuestionCheck[] }) {
  return (
    <ul className="space-y-1.5">
      {checks.map((check) => (
        <li key={check.name} className="text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="truncate font-mono">{check.name}</span>
            <ReviewChip tone={statusTone(check.passed)}>
              {check.passed ? "passed" : "failed"}
            </ReviewChip>
          </div>
          {check.detail ? (
            <p className="mt-0.5 text-[var(--review-foreground-2)] leading-5">{check.detail}</p>
          ) : null}
          {check.evidence ? (
            <p className="mt-0.5 whitespace-pre-wrap font-mono text-[var(--review-muted)]">
              {check.evidence}
            </p>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

/** One compact judge cell: label, pass/fail chip, one line of verdict, details on demand. */
function JudgeRow({
  label,
  passed,
  verdict,
  rationale,
  agreement,
  badge,
  details,
}: {
  label: string;
  passed: boolean | null | undefined;
  verdict?: string | null;
  rationale?: string | null;
  agreement?: string | null;
  /** An extra chip beside the label, e.g. "verified by code". */
  badge?: string | null;
  /** Extra content shown only when expanded, e.g. the answer check's recorded checks. */
  details?: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const expandable = Boolean(rationale || agreement || details);
  return (
    <div className="review-judge-row" data-status={statusTone(passed)} data-testid="judge-row">
      <div className="flex items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-1.5">
          <p className="truncate font-medium text-[13px]" title={label}>
            {label}
          </p>
          {badge ? <ReviewChip tone="accent">{badge}</ReviewChip> : null}
        </div>
        <ReviewChip tone={statusTone(passed)}>
          {passed == null ? "not measured" : passed ? "pass" : "fail"}
        </ReviewChip>
      </div>
      <div className="mt-0.5 flex min-h-4 min-w-0 items-baseline gap-2">
        {verdict ? (
          <span className="min-w-0 truncate text-[var(--review-muted)] text-xs" title={verdict}>
            {verdict}
          </span>
        ) : null}
        {expandable ? (
          <span className="ml-auto shrink-0">
            <SeeMore open={open} onToggle={() => setOpen((value) => !value)} />
          </span>
        ) : null}
      </div>
      {open ? (
        <div className="mt-2 space-y-2 border-[var(--review-border)] border-t pt-2">
          {rationale ? (
            <p className="text-[13px] text-[var(--review-foreground-2)] leading-6">{rationale}</p>
          ) : null}
          {details}
          {agreement ? <p className="text-[var(--review-muted)] text-xs">{agreement}</p> : null}
        </div>
      ) : null}
    </div>
  );
}

/** ``answer_computed``'s detail when the question's own program computed its key (task-147). */
const VERIFIED_BY_CODE = "Answer verified by code";

function answerCheck(detail: QuestionDetail) {
  const checks = detail.validation_checks;
  const computed = checks.find((check) => check.name === "answer_computed");
  const verifiedByCode = computed?.passed === true && computed.detail === VERIFIED_BY_CODE;
  const failed = checks.filter((check) => !check.passed);
  const passed = checks.length > 0 ? failed.length === 0 : detail.validation_passed;
  const verdict =
    failed.length > 0
      ? `Failed: ${failed.map((check) => check.name).join(", ")}`
      : checks.length > 0
        ? `${checks.length} check${checks.length === 1 ? "" : "s"} passed`
        : null;
  return { passed, verdict, verifiedByCode };
}

function metricOf(detail: QuestionDetail, id: MetricResult["metric"]) {
  return detail.pedagogical_eval?.metrics?.find((metric) => metric.metric === id) ?? null;
}

/**
 * The judges a professor weighs a question against, as one compact strip: the deterministic
 * answer check (its recorded checks behind "See more"), the difficulty and topic judges, and
 * one cell per custom rule. Issues and generatability are not shown even when an older
 * question still carries them.
 */
export function JudgeRail({
  detail,
  subtopicNames,
  summary,
}: {
  detail: QuestionDetail;
  /** Taxonomy subtopic id → name, to spell out the topic judge's proposal. */
  subtopicNames?: ReadonlyMap<number, string>;
  /** Shown in the header row in place of the "Judges" label, e.g. the queue's progress. */
  summary?: React.ReactNode;
}) {
  const evaluation = detail.pedagogical_eval;
  const answer = answerCheck(detail);
  const difficulty = metricOf(detail, "difficulty");
  const subtopic = metricOf(detail, "subtopic");
  const customResults = detail.custom_results ?? [];

  const proposedSubtopics = (subtopic?.proposed_subtopic_ids ?? []).map(
    (id) => subtopicNames?.get(id) ?? `#${id}`,
  );
  function agreement(name: string) {
    const metric = detail.judge_trust?.metrics[name];
    if (!metric) return null;
    const record = `${metric.agreements}/${metric.observations} agreements`;
    return metric.audit_revoked
      ? `${record} · Trust removed after a spot check`
      : `${record} · ${metric.trusted ? "Trusted" : "Learning"}`;
  }
  const note = [
    detail.question.trust_provenance === "audit"
      ? "Spot check: one in ten questions from trusted judges comes back for your review."
      : null,
    detail.question.live_generated
      ? "Generated live for a student who had nothing left to answer, so they may already have seen it. Rejecting it stops it from being served again."
      : null,
  ]
    .filter(Boolean)
    .join(" ");
  const failedChecks = detail.validation_checks.filter((check) => !check.passed).length;

  return (
    <section
      className="review-panel rounded-[1rem] border px-3 py-2.5"
      aria-label="Judges"
      data-testid="judge-rail"
    >
      <div className="mb-2 flex items-center justify-between gap-3 px-1">
        <div className="flex min-w-0 grow flex-wrap items-center gap-x-4 gap-y-1">
          {summary ?? <span className="review-eyebrow">Judges</span>}
        </div>
        <CourseLink
          href={`/questions/${detail.question.id}`}
          className="inline-flex shrink-0 items-center gap-1 text-[var(--review-accent)] text-xs hover:underline"
        >
          Open detail page
          <ExternalLink className="size-3.5" />
        </CourseLink>
      </div>
      {note ? <p className="mb-2 px-1 text-[var(--review-muted)] text-xs">{note}</p> : null}
      <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
        <JudgeRow
          label="Answer check"
          passed={answer.passed}
          verdict={answer.verdict}
          badge={answer.verifiedByCode ? "verified by code" : null}
          details={
            detail.validation_checks.length > 0 ? (
              <>
                <CheckList checks={detail.validation_checks} />
                {failedChecks > 0 ? (
                  <p className="text-[var(--review-critical)] text-xs">
                    {failedChecks} blocking check{failedChecks === 1 ? "" : "s"} failed.
                  </p>
                ) : null}
              </>
            ) : null
          }
        />
        <JudgeRow
          label="Difficulty"
          passed={difficulty?.passed}
          verdict={
            difficulty?.proposed_difficulty
              ? `Judge says ${DIFFICULTY_LABEL[difficulty.proposed_difficulty]}`
              : null
          }
          rationale={difficulty?.rationale ?? difficulty?.error_detail}
          agreement={agreement("difficulty")}
        />
        <JudgeRow
          label="Topic"
          passed={subtopic?.passed}
          verdict={
            proposedSubtopics.length > 0 ? `Judge says ${proposedSubtopics.join(", ")}` : null
          }
          rationale={subtopic?.rationale ?? subtopic?.error_detail}
          agreement={agreement("subtopic")}
        />
        {customResults.map((result) => (
          <JudgeRow
            key={result.judge_id}
            label={result.rule_text}
            passed={result.passed}
            verdict={result.kind === "pattern" ? "Custom rule - pattern" : "Custom rule"}
            rationale={result.reason}
            agreement={agreement(`custom:${result.judge_id}`)}
          />
        ))}
      </div>
      {!difficulty && !subtopic && evaluation?.skip_reason ? (
        <p className="mt-2 px-1 text-[var(--review-muted)] text-xs">
          Judges did not run - {evaluation.skip_reason}.
        </p>
      ) : null}
    </section>
  );
}

export function OutcomeBanner({ review }: { review: ReviewOut }) {
  const outcome = review.outcome;
  if (!outcome) {
    return (
      <div className="review-banner" data-tone="muted">
        <CircleSlash className="mt-0.5 size-4 shrink-0 text-[var(--review-muted)]" />
        <div>
          <div className="review-banner-title">Review saved - nothing was measured</div>
          <p className="review-banner-copy">
            The verdict landed, but this question had no completed judge outcome to compare against.
          </p>
        </div>
      </div>
    );
  }

  const destructive = outcome.cell === "missed" || outcome.cell === "confirmed_bad";
  return (
    <div className="review-banner" data-tone={destructive ? "critical" : "ok"}>
      {destructive ? (
        <AlertCircle className="mt-0.5 size-4 shrink-0 text-[var(--review-critical)]" />
      ) : (
        <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-[var(--review-ok)]" />
      )}
      <div className="min-w-0 grow">
        <div className="review-banner-title">{outcome.cell.replace(/_/g, " ")}</div>
        <div className="review-banner-copy space-y-1">
          <p>{outcome.action}</p>
          {outcome.attributed_labels.length > 0 ? (
            <p>Judges named at fault: {outcome.attributed_labels.join(", ")}.</p>
          ) : null}
          {outcome.refresh_error ? <p>{outcome.refresh_error}</p> : null}
        </div>
      </div>
    </div>
  );
}

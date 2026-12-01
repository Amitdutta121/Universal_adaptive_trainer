"use client";

import { Loader2Icon, PlayIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { readApiError } from "@/lib/api/client";
import type { RunCodeResult } from "./registry";

type RunState =
  | { kind: "idle" }
  | { kind: "running" }
  | { kind: "done"; result: RunCodeResult }
  | { kind: "error"; message: string };

const READS_INPUT = /\binput\s*\(/;

/**
 * Run the draft before submitting: what it prints, its error, or that it timed out. Nothing is
 * graded. A stdin box appears only when the code calls `input()`.
 */
export function RunPanel({
  questionKey,
  code,
  onRun,
}: {
  /** Clears the output when the question changes. */
  questionKey: number;
  code: string;
  onRun: (code: string, stdin: string) => Promise<RunCodeResult>;
}) {
  const [stdin, setStdin] = useState("");
  const [state, setState] = useState<RunState>({ kind: "idle" });
  // A run that returns after the question changed is dropped.
  const generation = useRef(0);

  // biome-ignore lint/correctness/useExhaustiveDependencies: reset on question change only
  useEffect(() => {
    generation.current += 1;
    setStdin("");
    setState({ kind: "idle" });
  }, [questionKey]);

  async function run() {
    const mine = ++generation.current;
    setState({ kind: "running" });
    try {
      const result = await onRun(code, stdin);
      if (mine === generation.current) setState({ kind: "done", result });
    } catch (error) {
      if (mine === generation.current)
        setState({
          kind: "error",
          message: readApiError(error)?.message ?? "Your code could not be run.",
        });
    }
  }

  const readsInput = READS_INPUT.test(code);
  const running = state.kind === "running";

  return (
    <div className="space-y-3" data-testid="run-panel">
      {readsInput ? (
        <div className="space-y-1.5">
          <label htmlFor={`stdin-${questionKey}`} className="font-medium text-foreground text-sm">
            Input
          </label>
          <Textarea
            id={`stdin-${questionKey}`}
            value={stdin}
            onChange={(event) => setStdin(event.target.value)}
            rows={2}
            placeholder="One line per input()"
            className="min-h-0 rounded-[0.9rem] font-mono text-[13px]"
          />
        </div>
      ) : null}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button
          type="button"
          variant="outline"
          className="rounded-full"
          disabled={running || code.trim() === ""}
          onClick={() => void run()}
        >
          {running ? <Loader2Icon className="animate-spin" /> : <PlayIcon />}
          Run
        </Button>
        <p className="text-muted-foreground text-xs">
          Ctrl+Enter (⌘+Enter on Mac) checks your answer.
        </p>
      </div>
      {state.kind === "done" ? <RunOutput result={state.result} /> : null}
      {state.kind === "error" ? (
        <p role="alert" className="text-destructive text-sm">
          {state.message}
        </p>
      ) : null}
    </div>
  );
}

function RunOutput({ result }: { result: RunCodeResult }) {
  const failed = result.timed_out || (result.exit_code ?? 1) !== 0;
  const status = result.timed_out
    ? "Timed out"
    : failed
      ? `Exited with code ${result.exit_code}`
      : null;
  const empty = !result.stdout && !result.stderr;
  return (
    <figure
      className="overflow-hidden rounded-[1rem] border border-slate-900/85 bg-slate-950"
      data-testid="run-output"
    >
      <figcaption className="flex items-center justify-between border-slate-800 border-b px-4 py-2 font-medium text-[11px] text-slate-400 uppercase tracking-[0.18em]">
        <span>Output</span>
        {status ? <span className="text-red-300 normal-case tracking-normal">{status}</span> : null}
      </figcaption>
      <pre className="max-h-72 overflow-auto whitespace-pre-wrap p-4 font-mono text-[13px] leading-6">
        {result.stdout ? <span className="text-slate-50">{result.stdout}</span> : null}
        {result.stderr ? <span className="text-red-300">{result.stderr}</span> : null}
        {empty ? <span className="text-slate-500">No output.</span> : null}
        {result.truncated ? <span className="text-slate-500">{"\n"}Output cut off.</span> : null}
      </pre>
    </figure>
  );
}

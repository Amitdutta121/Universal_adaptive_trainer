"use client";

import { ChartBlock } from "@/components/tutorial/chart-block";
import { MermaidBlock } from "@/components/tutorial/mermaid-block";
import type { Stimulus } from "@/lib/api/types";
import { cn } from "@/lib/utils";
import { CodeStimulus } from "./code-stimulus";
import { TableStimulus } from "./table-stimulus";

/** Where a stored SVG is served (`app/web/routes/api/figures.py`). */
export function figureSrc(file: string): string {
  return `/api/figures/${file}`;
}

/**
 * What a question gives the student to read beside its prompt (ADR-086), one renderer per
 * `stimulus.kind`. Diagrams run Mermaid with `securityLevel: "strict"`; charts are data-only
 * Chart.js; an SVG is shown through `<img>`, never inlined, so a script inside it cannot run.
 * `svgSrc` overrides where an SVG is loaded from (the figure experiment's static files).
 */
export function StimulusRenderer({
  stimulus,
  svgSrc,
  className,
}: {
  stimulus: Stimulus;
  svgSrc?: string;
  className?: string;
}) {
  switch (stimulus.kind) {
    case "code":
      return (
        <CodeStimulus source={stimulus.source} language={stimulus.language} className={className} />
      );
    case "table":
      return (
        <TableStimulus
          columns={stimulus.columns}
          rows={stimulus.rows}
          alt={stimulus.alt}
          caption={stimulus.caption}
          className={className}
        />
      );
    case "diagram":
    case "chart":
    case "svg": {
      const caption = stimulus.caption || undefined;
      return (
        <div
          className={cn("rounded-xl border border-border/60 bg-white p-4", className)}
          data-testid={`${stimulus.kind}-stimulus`}
        >
          {stimulus.kind === "diagram" ? (
            <MermaidBlock source={stimulus.source} caption={caption} alt={stimulus.alt} />
          ) : stimulus.kind === "chart" ? (
            <ChartBlock chart={stimulus.chart} caption={caption} alt={stimulus.alt} />
          ) : (
            <figure className="space-y-2">
              {/* biome-ignore lint/performance/noImgElement: a generated SVG, not an optimisable photo */}
              <img
                src={svgSrc ?? figureSrc(stimulus.file)}
                alt={stimulus.alt}
                className="mx-auto block h-auto max-h-[22rem] w-auto max-w-full"
              />
              {caption ? (
                <figcaption className="text-muted-foreground text-sm">{caption}</figcaption>
              ) : null}
            </figure>
          )}
        </div>
      );
    }
    default:
      return null;
  }
}

export { asStimulus, promptStimulus } from "./as-stimulus";

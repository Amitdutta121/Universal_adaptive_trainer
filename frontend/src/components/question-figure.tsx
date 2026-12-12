"use client";

import { StimulusRenderer } from "@/components/stimulus/stimulus-renderer";
import type { QuestionFigure as Figure, Stimulus } from "@/lib/api/types";

export { figureSrc } from "@/components/stimulus/stimulus-renderer";

/** A legacy figure (ADR-080) as the stimulus it is: a computed figure is a stored SVG. */
export function figureAsStimulus(figure: Figure): Stimulus {
  return figure.kind === "computed"
    ? { kind: "svg", file: figure.file, alt: figure.alt, caption: figure.caption }
    : figure;
}

/**
 * The figure of a question written before blueprints (ADR-080), under its prompt. Drawn by the
 * stimulus renderer, so a legacy figure and a blueprint stimulus look the same.
 * `src` overrides where a computed figure is loaded from (the figure experiment's static files).
 */
export function QuestionFigure({
  figure,
  src,
  className,
}: {
  figure: Figure;
  src?: string;
  className?: string;
}) {
  return <StimulusRenderer stimulus={figureAsStimulus(figure)} svgSrc={src} className={className} />;
}

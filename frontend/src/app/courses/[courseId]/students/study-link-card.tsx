"use client";

import { Download, Link as LinkIcon, Trash2 } from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { studyFor } from "@/app/students/study/study-config";
import { CopyButton } from "@/components/copy-button";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { BASE_PATH } from "@/lib/env";

/** Pseudonymised research exports (ADR-091): keyed by participant code, no username or email. */
const EXPORTS = [
  { file: "participants.csv", label: "Participants" },
  { file: "responses.csv", label: "Quiz responses" },
  { file: "adaptive-practice.csv", label: "Adaptive practice" },
  { file: "tutorial-views.csv", label: "Adaptive tutorials" },
];

/** The course's learning-study link (ADR-090); nothing for a course without a study. */
export function StudyLinkCard({ courseId }: { courseId: number }) {
  const [origin, setOrigin] = useState("");
  useEffect(() => setOrigin(window.location.origin), []);
  if (!studyFor(courseId)) return null;

  const path = `/students/study/${courseId}`;
  const url = origin ? `${origin}${BASE_PATH}${path}` : path;
  return (
    <Card className="border-border/70">
      <CardHeader className="gap-2">
        <div className="flex items-center gap-2 text-muted-foreground text-xs uppercase tracking-[0.18em]">
          <LinkIcon className="size-3.5" />
          Study link
        </div>
        <CardTitle className="text-xl">Learning study</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-col gap-2 md:flex-row">
          <Input aria-label="Study link" value={url} readOnly className="font-mono text-xs" />
          <div className="flex gap-2">
            <CopyButton text={url} label="Copy link" copiedLabel="Copied" />
            <Button asChild variant="secondary" size="sm">
              <Link href={path as Route} target="_blank">
                Open
              </Link>
            </Button>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
          <span className="text-muted-foreground">Download data (CSV)</span>
          {EXPORTS.map((item) => (
            <a
              key={item.file}
              href={`/api/courses/${courseId}/study/${item.file}`}
              download
              className="inline-flex items-center gap-1 underline underline-offset-4 hover:text-foreground"
            >
              <Download className="size-3.5" />
              {item.label}
            </a>
          ))}
        </div>
        <div className="flex flex-col gap-2 border-border/60 border-t pt-3 md:flex-row md:items-center">
          <span className="shrink-0 text-muted-foreground text-sm">Withdraw a participant</span>
          <Input
            aria-label="Participant code, username or email"
            placeholder="Participant code, username or email"
            className="text-sm md:max-w-xs"
          />
          {/* TODO(real): delete the participant and all their study data (ADR-091). */}
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="text-destructive"
            onClick={() => toast.info("Deleting participant data is not available yet.")}
          >
            <Trash2 />
            Delete participant data
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

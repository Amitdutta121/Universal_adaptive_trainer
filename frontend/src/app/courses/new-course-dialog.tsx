"use client";

/**
 * The "New course" modal on My courses: a name, an optional description, and (collapsed) the
 * question blueprints the course may use (ADR-086). Every offerable blueprint is on by default;
 * the list is sent only when the professor changed it, so the server's default stands otherwise.
 *
 * The course is then set up by chatting, on the course assistant page it opens on
 * (`app/courses/[courseId]/assistant`). The assistant sets the
 * subject (`set_course_subject`) once it knows what is taught; until then the course is
 * "Something else" (`custom`), so nothing about any one subject is assumed.
 */

import { ChevronDownIcon } from "lucide-react";
import { useMemo, useState } from "react";
import { QueryError } from "@/components/query-state";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useAssessmentCatalog, useCreateCourse } from "@/lib/api/queries";
import { coursePath } from "@/lib/course";
import { BASE_PATH } from "@/lib/env";
import { cn } from "@/lib/utils";
import { BlueprintGroups, offerableBlueprintIds } from "./question-type-picker";

export function NewCourseDialog({ onOpenChange }: { onOpenChange: (open: boolean) => void }) {
  const createCourse = useCreateCourse();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const catalog = useAssessmentCatalog();
  const groups = useMemo(() => catalog.data?.blueprint_groups ?? [], [catalog.data]);
  const offerable = useMemo(() => offerableBlueprintIds(groups), [groups]);
  // `null` until the professor changes the selection: every offerable blueprint.
  const [chosen, setChosen] = useState<Set<string> | null>(null);
  const [showBlueprints, setShowBlueprints] = useState(false);
  const selected = chosen ?? new Set(offerable);
  const noneChosen = chosen !== null && chosen.size === 0;

  function setBlueprint(id: string, on: boolean) {
    const next = new Set(selected);
    if (on) next.add(id);
    else next.delete(id);
    setChosen(next);
  }

  async function create() {
    if (!name.trim()) return;
    try {
      const course = await createCourse.mutateAsync({
        name: name.trim(),
        description: description.trim() || null,
        // No subject is assumed: "Something else" until the assistant sets the real one from
        // what the professor teaches (`set_course_subject`).
        subject: "custom",
        ...(chosen !== null ? { allowed_blueprints: offerable.filter((id) => chosen.has(id)) } : {}),
      });
      // A full load into the new course: query keys do not name a course (see courses-screen).
      window.location.assign(BASE_PATH + coursePath(course.id, "/assistant"));
    } catch {
      // Rendered below with the backend's own wording.
    }
  }

  return (
    <Dialog open onOpenChange={(next) => !createCourse.isPending && onOpenChange(next)}>
      <DialogContent className={cn(showBlueprints ? "sm:max-w-3xl" : "sm:max-w-lg")}>
        <DialogHeader>
          <DialogTitle className="text-lg">New course</DialogTitle>
          <DialogDescription>The course assistant sets up the rest with you.</DialogDescription>
        </DialogHeader>
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            void create();
          }}
        >
          <div className="space-y-2">
            <Label htmlFor="new-course-name">Course name</Label>
            <Input
              id="new-course-name"
              value={name}
              maxLength={200}
              autoFocus
              placeholder="e.g. CS 135 · Intro to Programming"
              onChange={(event) => setName(event.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="new-course-description">
              Description <span className="text-muted-foreground">(optional)</span>
            </Label>
            <Textarea
              id="new-course-description"
              value={description}
              maxLength={2000}
              rows={2}
              placeholder="Term, section, who it is for…"
              onChange={(event) => setDescription(event.target.value)}
            />
          </div>
          {groups.length > 0 ? (
            <div className="rounded-lg border">
              <button
                type="button"
                aria-expanded={showBlueprints}
                onClick={() => setShowBlueprints((open) => !open)}
                className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm"
              >
                Question blueprints
                <span className="text-muted-foreground text-xs">
                  {offerable.filter((id) => selected.has(id)).length} of {offerable.length}
                </span>
                <ChevronDownIcon
                  className={cn("ml-auto size-4 transition-transform", showBlueprints && "rotate-180")}
                />
              </button>
              {showBlueprints ? (
                <div className="max-h-[50vh] overflow-y-auto border-t px-3 py-3">
                  <BlueprintGroups groups={groups} chosen={selected} setBlueprint={setBlueprint} />
                </div>
              ) : null}
            </div>
          ) : null}
          {createCourse.error ? <QueryError error={createCourse.error} /> : null}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" size="sm" disabled={!name.trim() || noneChosen || createCourse.isPending}>
              {createCourse.isPending ? "Creating…" : "Create course"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

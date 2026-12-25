"use client";

/** The header-mode student profile (`/students/profile`): the display name, set on every joined study. */

import { ArrowLeft } from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { useState } from "react";
import { QueryError, TableSkeleton } from "@/components/query-state";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useReloadOn401, type WhoAmI } from "@/lib/api/auth";
import { type StudyMembership, useStudyMine, useStudyProfile } from "@/lib/api/study";
import { StudentGate } from "../student-gate";
import { greetingName } from "../student-home";

const CARD = "rounded-xl border-border/80 bg-white shadow-sm";
const MAX_NAME = 80;

export function ProfileScreen() {
  return <StudentGate>{(whoami) => <Profile whoami={whoami} />}</StudentGate>;
}

function Profile({ whoami }: { whoami: WhoAmI }) {
  const mine = useStudyMine(true);
  useReloadOn401(mine.error);
  return (
    <div className="mx-auto w-full max-w-md space-y-5">
      <Link
        href={"/students" as Route}
        className="inline-flex items-center gap-1 text-muted-foreground text-sm hover:text-foreground"
      >
        <ArrowLeft className="size-3.5" />
        Studies
      </Link>
      <h1 className="font-heading font-semibold text-3xl tracking-[-0.03em]">Profile</h1>
      {mine.isPending ? (
        <TableSkeleton rows={2} />
      ) : mine.isError ? (
        <QueryError error={mine.error} />
      ) : (
        <NameForm initial={greetingName(whoami, mine.data)} memberships={mine.data} />
      )}
    </div>
  );
}

function NameForm({ initial, memberships }: { initial: string; memberships: StudyMembership[] }) {
  const profile = useStudyProfile();
  useReloadOn401(profile.error);
  const [name, setName] = useState(initial);
  const [saved, setSaved] = useState(false);
  const trimmed = name.trim();
  const valid = trimmed.length > 0 && trimmed.length <= MAX_NAME;

  const save = async () => {
    setSaved(false);
    for (const { course_id } of memberships) {
      await profile.mutateAsync({ courseId: course_id, displayName: trimmed });
    }
    setSaved(true);
  };

  return (
    <Card className={CARD}>
      <CardContent className="py-2">
        <form
          noValidate
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (valid) save().catch(() => setSaved(false));
          }}
        >
          <div className="space-y-1.5">
            <Label htmlFor="display-name">Display name</Label>
            <Input
              id="display-name"
              value={name}
              maxLength={MAX_NAME}
              onChange={(event) => {
                setName(event.target.value);
                setSaved(false);
              }}
            />
          </div>
          {profile.isError ? <QueryError error={profile.error} /> : null}
          <div className="flex items-center gap-3">
            <Button
              type="submit"
              className="rounded-full px-4"
              disabled={!valid || profile.isPending || memberships.length === 0}
            >
              Save
            </Button>
            {saved ? (
              <span role="status" className="text-muted-foreground text-sm">
                Saved
              </span>
            ) : null}
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

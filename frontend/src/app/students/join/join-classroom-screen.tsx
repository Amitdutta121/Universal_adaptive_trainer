"use client";

import {
  ArrowLeft,
  ArrowRight,
  Link as LinkIcon,
  RotateCcw,
  Target,
  TrendingUp,
} from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { EmptyState, QueryError, TableSkeleton } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { readApiError } from "@/lib/api/client";
import {
  useCreateStudent,
  useProdQuestionSet,
  useTaxonomyClassroom,
  useQuestionSet,
  useResumeStudent,
  useStartTrainingSession,
} from "@/lib/api/queries";
import {
  clearLearnerIdentity,
  type LearnerIdentity,
  loadLearnerIdentity,
  rememberedLearnerEmail,
  rememberedLearnerName,
  saveLearnerIdentity,
} from "./learner-identity";
import { fetchStudyLearner, useStudyParticipant } from "@/lib/api/study";
import { LOOKS_LIKE_EMAIL, markActiveLearner } from "../study/study-progress";
import { TrainingPicker } from "./training-picker";

// A deliberately loose client-side check: something@something.tld. The backend's
// EmailStr is the real gate; this only stops an obviously-incomplete submit.

// Landing page for a classroom link (`/students/join?set=<id>`). A first-time
// visitor enrols and starts a run; a returning browser is recognised by the
// resume token it stored last time (ADR-041) and is offered its in-progress
// session instead of a name field that the uniqueness rule would reject.
export function JoinClassroomScreen() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const rawSetId = searchParams.get("set");
  const isProdLink = rawSetId === "prod";
  // A taxonomy's own classroom link: resolves to whatever snapshot it currently serves.
  const taxonomyId = useMemo(() => {
    const parsed = Number(searchParams.get("taxonomy"));
    return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
  }, [searchParams]);
  // A missing or non-numeric `set` query param renders as a broken-link
  // state below rather than a query error, since there is no id to query with.
  const explicitSetVersionId = useMemo(() => {
    const parsed = Number(rawSetId);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
  }, [rawSetId]);

  const frozenClassroom = useQuestionSet(explicitSetVersionId ?? 0, {
    enabled: explicitSetVersionId !== null,
  });
  const prodClassroom = useProdQuestionSet({ enabled: isProdLink });
  const taxonomyClassroom = useTaxonomyClassroom(taxonomyId);
  const classroom =
    taxonomyId !== null ? taxonomyClassroom : isProdLink ? prodClassroom : frozenClassroom;
  const createStudent = useCreateStudent();
  const startTrainingSession = useStartTrainingSession();
  const resumeStudent = useResumeStudent();

  // Opened from the study page (`&study=<courseId>`): the logged-in participant trains as their
  // account's classroom learner (ADR-090), without the join form.
  const studyCourseId = useMemo(() => {
    const parsed = Number(searchParams.get("study"));
    return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
  }, [searchParams]);
  const isStudy = studyCourseId !== null;
  const studyMe = useStudyParticipant(studyCourseId);
  const studyParticipant = studyMe.data ?? null;

  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [identity, setIdentity] = useState<LearnerIdentity | null>(null);
  const resolvedSetVersionId = classroom.data?.id ?? explicitSetVersionId;
  // A link that follows whatever the professor last froze (a taxonomy's link, or the
  // legacy prod link), rather than one fixed snapshot.
  const isMovingLink = isProdLink || taxonomyId !== null;
  const hasTarget = isMovingLink || explicitSetVersionId !== null;

  // Read the per-browser identity once, on the client. Prefill the name and
  // email fields from it (or the legacy name-only key) for a visitor who has no
  // identity.
  // A study participant never uses whoever this browser last joined as: their identity comes from
  // the study (below).
  useEffect(() => {
    if (isStudy) return;
    setIdentity(loadLearnerIdentity());
    setDisplayName(rememberedLearnerName());
    setEmail(rememberedLearnerEmail());
  }, [isStudy]);

  // Study mode: the participant's classroom learner, which the backend enrols on first use.
  // Once per identity; the resume check below then runs as usual.
  const studyEnrolRequested = useRef(false);
  const [studyEnrolError, setStudyEnrolError] = useState<unknown>(null);
  useEffect(() => {
    if (!isStudy || studyCourseId === null || !studyParticipant) return;
    if (identity || studyEnrolRequested.current) return;
    studyEnrolRequested.current = true;
    fetchStudyLearner(studyCourseId).then(
      (learner) => {
        const joined: LearnerIdentity = {
          studentId: learner.student_id,
          resumeToken: learner.resume_token,
          displayName: `${studyParticipant.username} (${studyParticipant.code})`,
          email: studyParticipant.email,
        };
        saveLearnerIdentity(joined);
        markActiveLearner(studyCourseId, learner.student_id);
        setIdentity(joined);
      },
      (error: unknown) => setStudyEnrolError(error),
    );
  }, [isStudy, studyCourseId, studyParticipant, identity]);

  // As soon as both the stored identity and the classroom id are known, ask the
  // backend who the token belongs to and whether a run is still open. Runs once
  // per mount; a 404 means the token outlived its database, so it is dropped and
  // the enrol form takes over.
  const resumeRequested = useRef(false);
  // biome-ignore lint/correctness/useExhaustiveDependencies: fire once when both inputs are ready
  useEffect(() => {
    if (!identity || resolvedSetVersionId === null || resumeRequested.current) return;
    resumeRequested.current = true;
    resumeStudent.mutate(
      { resume_token: identity.resumeToken, set_version_id: resolvedSetVersionId },
      {
        onError: (error) => {
          if (readApiError(error)?.status === 404) {
            clearLearnerIdentity();
            // The study's student is gone too (a reset database): the backend enrols it again.
            if (isStudy) {
              studyEnrolRequested.current = false;
              resumeRequested.current = false;
            }
            setIdentity(null);
          }
        },
      },
    );
  }, [identity, resolvedSetVersionId]);

  const forgetIdentity = () => {
    clearLearnerIdentity();
    setIdentity(null);
    resumeStudent.reset();
    setDisplayName("");
    setEmail("");
  };

  const trimmedName = displayName.trim();
  const trimmedEmail = email.trim();
  const enrolReady = trimmedName.length > 0 && LOOKS_LIKE_EMAIL.test(trimmedEmail);

  const joinClassroom = async () => {
    if (resolvedSetVersionId === null || !enrolReady) return;

    try {
      // A first enrol still creates a fresh student row; a name collision
      // (surfaced by createStudent.isError below) is the uniqueness rule working,
      // and the returning-learner path above is how a student avoids hitting it.
      const learner = await createStudent.mutateAsync({
        display_name: trimmedName,
        email: trimmedEmail,
      });
      // Stored before the run starts: starting it sends the token (ADR-060), and a learner
      // whose start fails can still resume instead of hitting the unique-name rule.
      const joined = {
        studentId: learner.id,
        resumeToken: learner.resume_token,
        displayName: trimmedName,
        email: trimmedEmail,
      };
      saveLearnerIdentity(joined);
      // Joined: the resume check below runs for the new identity and the learner then picks
      // auto mode or a topic to learn (ADR-085) instead of being dropped into a run.
      setIdentity(joined);
    } catch {
      // Mutation state already carries the backend error for rendering.
    }
  };

  // Start a new run for an already-known learner, keeping their measured state: auto mode,
  // or Learn on one topic (ADR-085) when `focusTopicId` is given.
  const [starting, setStarting] = useState<"auto" | number | null>(null);
  const continueAsIdentity = async (focusTopicId?: number) => {
    if (resolvedSetVersionId === null || !identity) return;
    setStarting(focusTopicId ?? "auto");
    try {
      const session = await startTrainingSession.mutateAsync({
        student_id: identity.studentId,
        set_version_id: resolvedSetVersionId,
        focus_topic_id: focusTopicId ?? null,
      });
      router.push(`/students/join/session/${session.id}` as Route);
    } catch (error) {
      // The one-active-session guard (409): a stale tab or a race already opened
      // a run. Re-resolve it and send the learner there rather than leaving them
      // on a dead button.
      if (readApiError(error)?.code === "active_session_exists") {
        try {
          const fresh = await resumeStudent.mutateAsync({
            resume_token: identity.resumeToken,
            set_version_id: resolvedSetVersionId,
          });
          if (fresh.active_session) {
            router.push(`/students/join/session/${fresh.active_session.id}` as Route);
            return;
          }
        } catch {
          // fall through to the rendered error
        }
      }
      // startTrainingSession.isError is rendered below.
    }
    setStarting(null);
  };

  const resumed = resumeStudent.data;
  const activeSession = resumed?.active_session ?? null;
  const activeSessionElsewhere =
    activeSession !== null && activeSession.set_version_id !== resolvedSetVersionId;

  if (isStudy) {
    return (
      <div className="mx-auto w-full max-w-4xl space-y-5">
        <Link
          href={`/students/study/${studyCourseId}` as Route}
          className="inline-flex w-fit items-center gap-1.5 text-[rgb(45_68_66)] text-sm hover:text-foreground"
        >
          <ArrowLeft className="size-4" />
          Study steps
        </Link>
        <div className="space-y-1">
          <p className="student-shell__eyebrow">Learning study</p>
          <h1 className="font-heading font-semibold text-3xl tracking-[-0.03em]">Practice</h1>
        </div>

        {!hasTarget ? (
          <EmptyState
            title="Practice is not set up yet"
            hint="Ask your instructor; the classroom link for this course is missing."
          />
        ) : null}
        {studyMe.data === null ? (
          <EmptyState
            title="You are logged out"
            hint="Log in on the study steps page, then open practice again."
          />
        ) : null}
        {studyMe.isError ? <QueryError error={studyMe.error} /> : null}
        {studyEnrolError ? <QueryError error={studyEnrolError} /> : null}
        {hasTarget && classroom.isError ? <QueryError error={classroom.error} /> : null}
        {createStudent.isError ? <QueryError error={createStudent.error} /> : null}
        {resumeStudent.isError && readApiError(resumeStudent.error)?.status !== 404 ? (
          <QueryError error={resumeStudent.error} />
        ) : null}
        {startTrainingSession.isError ? <QueryError error={startTrainingSession.error} /> : null}

        {activeSession ? (
          <Card className="border-border/70">
            <CardContent className="flex flex-col gap-4 py-1 sm:flex-row sm:items-center">
              <p className="min-w-0 flex-1 text-sm leading-6">
                {activeSessionElsewhere
                  ? `You have a session in progress in ${
                      activeSession.set_label ?? "another classroom"
                    }. Finish it first.`
                  : "You have a practice session in progress."}
              </p>
              <Button
                className="rounded-full px-5"
                onClick={() => router.push(`/students/join/session/${activeSession.id}` as Route)}
              >
                <ArrowRight />
                Resume session
              </Button>
            </CardContent>
          </Card>
        ) : null}

        {hasTarget && resolvedSetVersionId !== null && identity && resumed && !activeSession ? (
          <TrainingPicker
            setVersionId={resolvedSetVersionId}
            learnerToken={identity.resumeToken}
            onStart={(focus) => void continueAsIdentity(focus)}
            starting={starting}
          />
        ) : !createStudent.isError && !classroom.isError && hasTarget && !activeSession ? (
          <TableSkeleton rows={4} />
        ) : null}
      </div>
    );
  }

  return (
    <>
      {/* No sidebar trigger (students have no console nav) and no taxonomy
          selector (a professor-only control with no meaning here -- and it
          can change the app's active syllabus, so it must never appear on
          a page a student can reach). */}
      <PageHeader
        title="Join classroom"
        summary="Start — or resume — an adaptive training session from this classroom."
        showSidebarTrigger={false}
        showTaxonomySelector={false}
      />

      {!hasTarget ? (
        <EmptyState
          title="This classroom link is incomplete"
          hint="The join URL must include a valid classroom id."
        />
      ) : null}

      {hasTarget && classroom.isError ? (
        <QueryError error={classroom.error} />
      ) : null}

      {hasTarget && classroom.data ? (
        <div className="mx-auto grid w-full max-w-4xl gap-4 lg:grid-cols-[1.1fr_0.9fr]">
          <Card className="border-border/70">
            <CardHeader className="gap-3">
              <div className="flex items-center gap-2 text-muted-foreground text-xs uppercase tracking-[0.18em]">
                <LinkIcon className="size-3.5" />
                Classroom snapshot
              </div>
              <CardTitle className="text-2xl">{classroom.data.label}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap gap-2">
                <Badge variant="outline">Set #{classroom.data.id}</Badge>
                <Badge variant="outline">{classroom.data.member_count} questions</Badge>
                {isMovingLink ? <Badge>Current classroom</Badge> : null}
                <Badge variant="outline">
                  Frozen{" "}
                  {new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(
                    new Date(classroom.data.created_at),
                  )}
                </Badge>
              </div>

              <p className="text-muted-foreground text-sm leading-6">
                {isMovingLink
                  ? "This link always opens the professor's current classroom snapshot."
                  : "This classroom always uses the exact question snapshot the professor froze for it, so everyone joining later is still training against the same set."}
              </p>

              {/* Short, plain-language restatement of the adaptive rules
                  (weakness-weighted roulette, BKT-driven difficulty,
                  low-priority reuse) so a student knows what to expect before
                  their first question. */}
              <div className="space-y-3 border-border/60 border-t pt-4">
                <div className="font-medium text-foreground text-sm">
                  How this training adapts to you
                </div>
                <ul className="space-y-3 text-sm leading-6">
                  <li className="flex items-start gap-2.5">
                    <Target className="mt-0.5 size-4 shrink-0 text-primary" />
                    <span>Questions favor the subtopics you're weakest in.</span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <TrendingUp className="mt-0.5 size-4 shrink-0 text-primary" />
                    <span>Difficulty follows your measured mastery, topic by topic.</span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <RotateCcw className="mt-0.5 size-4 shrink-0 text-primary" />
                    <span>A used question resurfaces only after others have had a turn.</span>
                  </li>
                </ul>
              </div>
            </CardContent>
          </Card>

          <Card className="border-border/70">
            <CardHeader>
              <CardTitle className="text-xl">
                {identity ? "Welcome back" : "Start learning"}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {identity ? (
                <div className="space-y-4">
                  {resumeStudent.isPending ? (
                    <p className="text-muted-foreground text-sm">Checking your saved progress…</p>
                  ) : resumed ? (
                    <>
                      <p className="text-sm leading-6">
                        You're training as{" "}
                        <span className="font-medium text-foreground">
                          {resumed.student.display_name}
                        </span>
                        {activeSession
                          ? activeSessionElsewhere
                            ? ` and have a session in progress in ${
                                activeSession.set_label ?? "another classroom"
                              }. You can run only one at a time.`
                            : " and have a session in progress on this classroom."
                          : ". Your measured mastery carries over to a new session."}
                      </p>

                      {startTrainingSession.isError ? (
                        <QueryError error={startTrainingSession.error} />
                      ) : null}

                      {activeSession ? (
                        <Button
                          type="button"
                          className="w-full"
                          onClick={() =>
                            router.push(`/students/join/session/${activeSession.id}` as Route)
                          }
                        >
                          <ArrowRight />
                          Resume session
                        </Button>
                      ) : (
                        <p className="text-muted-foreground text-sm">
                          Start auto mode or pick a topic to learn below.
                        </p>
                      )}
                    </>
                  ) : (
                    <QueryError error={resumeStudent.error} />
                  )}

                  <button
                    type="button"
                    className="text-muted-foreground text-xs underline underline-offset-4 hover:text-foreground"
                    onClick={forgetIdentity}
                  >
                    Not {identity.displayName}? Use a different name
                  </button>
                </div>
              ) : (
                <>
                  <div className="space-y-2">
                    <label className="font-medium text-sm" htmlFor="learner-name">
                      Learner name
                    </label>
                    <Input
                      id="learner-name"
                      value={displayName}
                      onChange={(event) => setDisplayName(event.target.value)}
                      maxLength={200}
                      placeholder="e.g. Ada Lovelace"
                      onKeyDown={(event) => {
                        if (event.key === "Enter") {
                          event.preventDefault();
                          void joinClassroom();
                        }
                      }}
                    />
                    <p className="text-muted-foreground text-sm">
                      Names must be unique. If someone already used yours, add an initial or cohort
                      tag.
                    </p>
                  </div>

                  <div className="space-y-2">
                    <label className="font-medium text-sm" htmlFor="learner-email">
                      Email
                    </label>
                    <Input
                      id="learner-email"
                      type="email"
                      autoComplete="email"
                      value={email}
                      onChange={(event) => setEmail(event.target.value)}
                      maxLength={320}
                      placeholder="you@school.edu"
                      onKeyDown={(event) => {
                        if (event.key === "Enter") {
                          event.preventDefault();
                          void joinClassroom();
                        }
                      }}
                    />
                    <p className="text-muted-foreground text-sm">
                      So your instructor can reach you about your progress.
                    </p>
                  </div>

                  {createStudent.isError ? <QueryError error={createStudent.error} /> : null}
                  {startTrainingSession.isError ? (
                    <QueryError error={startTrainingSession.error} />
                  ) : null}

                  <Button
                    type="button"
                    className="w-full"
                    disabled={
                      !enrolReady || createStudent.isPending || startTrainingSession.isPending
                    }
                    onClick={() => void joinClassroom()}
                  >
                    <ArrowRight />
                    Join classroom
                  </Button>
                </>
              )}

              <p className="text-center text-muted-foreground text-xs">
                Instructor Studio: <Link href="/courses">manage classrooms and learners</Link>
              </p>
            </CardContent>
          </Card>
        </div>
      ) : null}

      {hasTarget && resolvedSetVersionId !== null && identity && resumed && !activeSession ? (
        <TrainingPicker
          setVersionId={resolvedSetVersionId}
          learnerToken={identity.resumeToken}
          onStart={(focus) => void continueAsIdentity(focus)}
          starting={starting}
        />
      ) : null}
    </>
  );
}

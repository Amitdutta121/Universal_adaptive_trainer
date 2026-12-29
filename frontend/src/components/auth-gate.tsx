"use client";

/**
 * Keeps the Instructor Studio behind a login, without any Next.js middleware.
 *
 * Middleware can't do this job here: the session cookie is httpOnly and only
 * meaningful to FastAPI, so the only way to know it's valid is to ask the
 * backend (`GET /api/auth/me`). `StudentChrome`'s routes never render this --
 * students reach their sessions anonymously by link (ADR-041) and must never
 * be asked to log in.
 *
 * In header mode (Keycloak gateway) there is no login page: a 401 reloads the page so the
 * gateway re-authenticates, and a signed-in student (403 `not_professor`) goes to `/students`.
 */

import type { Route } from "next";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { QueryError } from "@/components/query-state";
import { isUnauthorized, useIsHeaderMode, useReloadOn401 } from "@/lib/api/auth";
import { ApiError } from "@/lib/api/client";
import { useCurrentUser } from "@/lib/api/queries";

const isNotProfessor = (error: unknown) =>
  error instanceof ApiError && error.status === 403 && error.code === "not_professor";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const currentUser = useCurrentUser();
  const headerMode = useIsHeaderMode();
  const reloadBlocked = useReloadOn401(headerMode ? currentUser.error : null);
  const failed = currentUser.isError;
  const notProfessor = isNotProfessor(currentUser.error);

  useEffect(() => {
    if (!failed || headerMode === undefined) return;
    if (!headerMode) router.replace("/login" as Route);
    else if (notProfessor) router.replace("/students" as Route);
  }, [failed, headerMode, notProfessor, router]);

  if (currentUser.isSuccess) return <>{children}</>;
  // Header mode errors other than the two handled above have nowhere to redirect to.
  if (headerMode && failed && !notProfessor) {
    if (!isUnauthorized(currentUser.error) || reloadBlocked) return <QueryError error={currentUser.error} />;
  }
  // Loading and error both render nothing rather than a flash of the console
  // -- the error case is about to redirect.
  return null;
}

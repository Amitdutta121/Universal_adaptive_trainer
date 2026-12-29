"use client";

/**
 * The root page in either auth mode. Password mode shows the landing page as before; header mode
 * (Keycloak gateway) has no landing page and sends the signed-in user on by role.
 *
 * The landing page stays in the server-rendered HTML but is not displayed until the mode is
 * known, so a header-mode visitor never sees it flash.
 */

import type { Route } from "next";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { QueryError } from "@/components/query-state";
import { Skeleton } from "@/components/ui/skeleton";
import { isUnauthorized, useAuthMode, useReloadOn401, useWhoAmI } from "@/lib/api/auth";

export function RootModeGate({ children }: { children: React.ReactNode }) {
  const mode = useAuthMode();
  if (mode.data?.mode === "header") return <HeaderModeRedirect />;
  // `display: contents` adds no box, so the landing page lays out exactly as on its own.
  return <div style={{ display: mode.isPending ? "none" : "contents" }}>{children}</div>;
}

function HeaderModeRedirect() {
  const router = useRouter();
  const whoami = useWhoAmI(true);
  const reloadBlocked = useReloadOn401(whoami.error);
  const role = whoami.data?.role;

  useEffect(() => {
    if (role) router.replace((role === "professor" ? "/courses" : "/students") as Route);
  }, [role, router]);

  if (whoami.isError && (!isUnauthorized(whoami.error) || reloadBlocked)) {
    return (
      <div className="mx-auto w-full max-w-md p-6">
        <QueryError error={whoami.error} />
      </div>
    );
  }
  return (
    <div className="flex min-h-screen items-center justify-center" aria-busy="true">
      <Skeleton className="h-2 w-40" />
    </div>
  );
}

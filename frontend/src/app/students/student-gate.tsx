"use client";

/**
 * The header-mode student pages (`/students`, `/students/profile`): signed in by the Keycloak
 * gateway, so they need the gateway identity. Password mode has no such pages; `/students` there
 * keeps its old redirect to the course list.
 */

import { LogOut } from "lucide-react";
import type { Route } from "next";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { QueryError, TableSkeleton } from "@/components/query-state";
import { Button } from "@/components/ui/button";
import {
  isUnauthorized,
  useAuthMode,
  useIsHeaderMode,
  useReloadOn401,
  useWhoAmI,
  type WhoAmI,
} from "@/lib/api/auth";

export function StudentGate({ children }: { children: (whoami: WhoAmI) => React.ReactNode }) {
  const router = useRouter();
  const headerMode = useIsHeaderMode();
  const whoami = useWhoAmI(headerMode === true);
  const reloadBlocked = useReloadOn401(whoami.error);

  useEffect(() => {
    if (headerMode === false) router.replace("/courses" as Route);
  }, [headerMode, router]);

  if (whoami.data) return <>{children(whoami.data)}</>;
  if (whoami.isError && (!isUnauthorized(whoami.error) || reloadBlocked)) {
    return <QueryError error={whoami.error} />;
  }
  return <TableSkeleton rows={3} />;
}

/** Header mode's log out: the gateway's logout URL. Hidden when there is none. */
export function GatewayLogoutButton() {
  const mode = useAuthMode();
  const url = mode.data?.mode === "header" ? mode.data.logout_url : null;
  if (!url) return null;
  return (
    <Button
      variant="outline"
      size="sm"
      className="rounded-full px-4"
      onClick={() => {
        window.location.href = url;
      }}
    >
      <LogOut />
      Log out
    </Button>
  );
}

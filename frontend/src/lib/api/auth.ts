/**
 * How this deployment authenticates (`GET /api/auth/mode`), and who the gateway says is signed in
 * (`GET /api/auth/whoami`).
 *
 * `password` is the app's own login (local dev, today's behaviour). `header` is production behind
 * the university's Keycloak gateway: identity comes from request headers on every call, the app
 * has no login, register or password screens, and a 401 means the gateway session lapsed, so a
 * page reload sends the browser back through the gateway.
 */

import { useQuery } from "@tanstack/react-query";
import type { Route } from "next";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, api, unwrap } from "./client";
import { useLogout } from "./queries";

// hand-typed until pnpm run api:types is rerun
export type AuthMode = { mode: "password" | "header"; logout_url: string | null };

// hand-typed until pnpm run api:types is rerun
export type WhoAmI = {
  role: "professor" | "student";
  email: string;
  name: string;
  external_id: string;
};

type RawCall = <T>(
  path: string,
  init?: object,
) => Promise<{ data?: T; error?: unknown; response: Response }>;

/**
 * The typed client, minus the path checking, for the routes `schema.d.ts` does not know yet.
 * The middleware (Accept header, course header) still runs.
 */
// hand-typed until pnpm run api:types is rerun
export const untypedApi = api as unknown as { GET: RawCall; POST: RawCall; PUT: RawCall };

export const authKeys = {
  mode: ["auth", "mode"] as const,
  whoami: ["auth", "whoami"] as const,
};

const PASSWORD_MODE: AuthMode = { mode: "password", logout_url: null };

/** The deployment's auth mode. Fixed for the life of the page, so fetched once. */
export const useAuthMode = () =>
  useQuery({
    queryKey: authKeys.mode,
    staleTime: Number.POSITIVE_INFINITY,
    queryFn: async (): Promise<AuthMode> => {
      try {
        return await unwrap(untypedApi.GET<AuthMode>("/api/auth/mode"));
      } catch (error) {
        // A backend from before header auth has no such route: it only knows passwords.
        if (error instanceof ApiError && error.status === 404) return PASSWORD_MODE;
        throw error;
      }
    },
  });

/** `true`/`false` once the mode is known (a failed lookup counts as password), `undefined` before. */
export function useIsHeaderMode(): boolean | undefined {
  const mode = useAuthMode();
  if (mode.isPending) return undefined;
  return mode.data?.mode === "header";
}

/** The signed-in gateway user. Header mode only; password mode answers 404. */
export const useWhoAmI = (enabled: boolean) =>
  useQuery({
    queryKey: authKeys.whoami,
    enabled,
    retry: false,
    staleTime: Number.POSITIVE_INFINITY,
    queryFn: () => unwrap(untypedApi.GET<WhoAmI>("/api/auth/whoami")),
  });

const RELOAD_KEY = "auth:reload-at";
export const RELOAD_WINDOW_MS = 10_000;

/**
 * Reloads the page so the gateway can re-authenticate, at most once per `RELOAD_WINDOW_MS`.
 * Returns `false` when held back, so a gateway that keeps answering 401 cannot loop the page.
 */
/** The page reload, behind an object so tests can replace it (jsdom's `location.reload` is fixed). */
export const pageReload = { run: () => window.location.reload() };

export function reloadForReauth(now: number = Date.now()): boolean {
  try {
    const last = Number(window.sessionStorage.getItem(RELOAD_KEY) ?? 0);
    if (now - last < RELOAD_WINDOW_MS) return false;
    window.sessionStorage.setItem(RELOAD_KEY, String(now));
  } catch {
    // No session storage means no loop guard: do not reload at all.
    return false;
  }
  pageReload.run();
  return true;
}

export const isUnauthorized = (error: unknown) =>
  error instanceof ApiError && error.status === 401;

/** Reloads once when `error` is a 401; `true` when the guard held the reload back. */
export function useReloadOn401(error: unknown): boolean {
  const unauthorized = isUnauthorized(error);
  const [blocked, setBlocked] = useState(false);
  useEffect(() => {
    if (unauthorized) setBlocked(!reloadForReauth());
  }, [unauthorized]);
  return blocked;
}

/**
 * Sign out, whichever mode: the app's own logout in password mode, the gateway's logout URL in
 * header mode. `visible` is false in header mode when the gateway has no logout URL.
 */
export function useSignOut() {
  const router = useRouter();
  const mode = useAuthMode();
  const logout = useLogout();
  const header = mode.data?.mode === "header";
  const logoutUrl = mode.data?.logout_url ?? null;

  const signOut = async () => {
    if (header) {
      if (logoutUrl) window.location.href = logoutUrl;
      return;
    }
    await logout.mutateAsync();
    router.push("/login" as Route);
  };

  return { visible: !header || logoutUrl !== null, pending: logout.isPending, signOut };
}

/**
 * Forwards the incoming request's cookies (and, in header mode, the gateway's identity headers)
 * to a server-side API call.
 *
 * A Server Component's own `fetch` calls never carry the browser's cookies --
 * unlike a same-origin browser request, there is no ambient session to reuse, so
 * a professor-only endpoint called from a Server Component 401s unless the
 * incoming request's `Cookie` header is attached explicitly. Import this only
 * from Server Components (`page.tsx` files that fetch directly); it depends on
 * `next/headers`, which breaks the build if pulled into a "use client" module.
 */

import { headers } from "next/headers";
import { COURSE_HEADER } from "@/lib/api/client";

/**
 * Header-mode identity (ADR-105): the gateway's headers, which Caddy has already stripped from
 * any request that did not come through the gateway. Forwarded as received; `X-Auth-Name` keeps
 * its raw UTF-8 bytes (read and re-sent as Latin-1), so the backend decodes it as usual.
 */
const GATEWAY_HEADERS = ["x-auth-user-id", "x-auth-email", "x-auth-name"] as const;

export async function forwardedCookieHeader(): Promise<Record<string, string>> {
  const incoming = await headers();
  const forwarded: Record<string, string> = {};
  const cookie = incoming.get("cookie");
  if (cookie) forwarded.Cookie = cookie;
  for (const name of GATEWAY_HEADERS) {
    const value = incoming.get(name);
    if (value) forwarded[name] = value;
  }
  return forwarded;
}

/**
 * The cookie plus the course the page belongs to. The browser client reads the
 * course from `window.location`; a Server Component has no window, so a page under
 * `/courses/[courseId]` passes its own `courseId` param here.
 */
export async function courseRequestHeaders(courseId: string): Promise<Record<string, string>> {
  return { ...(await forwardedCookieHeader()), [COURSE_HEADER]: courseId };
}

import type { NextConfig } from "next";

/**
 * The browser talks to `/api/*` on this origin and Next forwards it to FastAPI.
 *
 * This keeps every request same-origin, so CORS is never involved in development
 * and the backend URL is never baked into the client bundle. `CORS_ALLOW_ORIGINS`
 * on the backend is only needed if the two are ever deployed so that the browser
 * reaches FastAPI directly instead of through this rewrite.
 */
const API_ORIGIN = process.env.API_ORIGIN ?? "http://127.0.0.1:8000";

/**
 * The URL prefix the app is served under, e.g. `/trainer` on ai.cse.unr.edu, where Caddy sends
 * `/trainer*` here and everything else to the separate home site. Empty (served at `/`) when unset.
 * Read at build time; `NEXT_PUBLIC_` so `BASE_PATH` in `src/lib/env.ts` sees the same value.
 */
const BASE_PATH = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

const nextConfig: NextConfig = {
  basePath: BASE_PATH || undefined,
  // Lets a production build (`NEXT_DIST_DIR=.next-prod`) sit beside a running dev server's `.next`.
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API_ORIGIN}/api/:path*` }];
  },
  // Professor screens moved under /courses/{id}; an old bookmark lands on the
  // course list rather than a 404.
  async redirects() {
    return ["books", "curriculum", "questions", "review", "coverage", "judges", "dashboard", "feedback"]
      .flatMap((section) => [`/${section}`, `/${section}/:path*`])
      // `/students` itself is the student home (header-mode auth); only the old roster redirects.
      .concat(["/students/roster"])
      .map((source) => ({ source, destination: "/courses", permanent: false }));
  },
  typedRoutes: true,
  // Opening the dev server from another machine (e.g. over Tailscale) needs its host listed, or
  // Next blocks its dev scripts and the page never becomes interactive. Comma-separated hosts in
  // DEV_ALLOWED_ORIGINS (frontend/.env.local); unset means localhost only, as before.
  allowedDevOrigins: (process.env.DEV_ALLOWED_ORIGINS ?? "")
    .split(",")
    .map((host) => host.trim())
    .filter(Boolean),
  experimental: {
    // Next's rewrite proxy kills the upstream connection after 30s by default
    // (dist/server/lib/router-utils/proxy-request.js). Coverage generation runs
    // one retrieval + LLM call per gap cell, sequentially -- a topic with a
    // dozen-plus gaps easily exceeds 30s even though the backend keeps working
    // and the request eventually succeeds server-side.
    proxyTimeout: 600_000,
    // Chat/book uploads go through the /api rewrite. Next buffers the body and
    // defaults to 10 MB; past that it truncates and the POST never finishes
    // cleanly. Match MAX_BOOK_UPLOAD_MB (200).
    proxyClientMaxBodySize: "200mb",
  },
};

export default nextConfig;

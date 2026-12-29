/**
 * The single typed entry point to the FastAPI backend.
 *
 * Every path, query parameter, request body and response shape is checked against
 * `schema.d.ts`, which is compiled from the backend's own OpenAPI document by
 * `pnpm run api:types`. Nothing here restates a backend model by hand.
 *
 * No other module may call `fetch` against the API, except the login call in
 * `queries.ts` -- fastapi-users' cookie router expects
 * `application/x-www-form-urlencoded`, which this client cannot produce.
 */

import createClient, { type Middleware } from "openapi-fetch";
import { loadLearnerIdentity } from "@/app/students/join/learner-identity";
import { API_BASE_URL, appPathname } from "@/lib/env";
import type { paths } from "./schema";

/** The error envelope produced by `app/errors.py`: `{"error": {code, message, detail?}}`. */
export interface ApiErrorBody {
  error: { code: string; message: string; detail?: string };
}

/** A failed API call, carrying the backend's own error vocabulary. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly detail?: string;

  constructor(status: number, code: string, message: string, detail?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.detail = detail;
  }

  /** True when retrying could plausibly succeed — the LLM provider was unreachable. */
  get isUpstream(): boolean {
    return this.status === 502;
  }

  /** True when the backend has no implementation behind this route yet (ADR: placeholders raise). */
  get isNotImplemented(): boolean {
    return this.status === 501;
  }
}

/** Every API request explicitly asks for the JSON error envelope. */
const acceptJson: Middleware = {
  async onRequest({ request }) {
    request.headers.set("Accept", "application/json");
    return request;
  },
};

/** The header naming the course a request works inside (`app/web/routes/api/deps.py`). */
export const COURSE_HEADER = "X-Course-Id";

/** Matches `courseIdFromPath` in `lib/course.ts`, which is a client module and not imported here. */
const COURSE_SEGMENT = /^\/courses\/(\d+)(?:\/|$)/;

/**
 * A browser request made from inside a course names that course.
 *
 * Read from the page's own URL rather than passed by each caller, so no screen
 * can forget it. A Server Component has no `window` and sets the header itself
 * (see `app/courses/[courseId]/questions/[question_id]/page.tsx`).
 */
const courseHeader: Middleware = {
  async onRequest({ request }) {
    if (typeof window === "undefined" || request.headers.has(COURSE_HEADER)) return request;
    const match = COURSE_SEGMENT.exec(appPathname());
    if (match) request.headers.set(COURSE_HEADER, match[1]);
    return request;
  },
};

/** The header carrying the learner's `resume_token` (`app/web/routes/api/students.py`). */
export const STUDENT_HEADER = "X-Student-Token";

/** Starting a run, and every call about one run or attempt, which the backend ties to the learner. */
const STUDENT_FLOW = /\/api\/(training-sessions|attempts)(\/|$)/;

/**
 * A student-flow request carries the learner's token (ADR-060).
 *
 * Run and attempt ids are sequential, so the backend answers 404 unless the run belongs to
 * the learner holding the token. Read from the browser's stored identity rather than passed
 * by each caller, like the course header above.
 */
const studentToken: Middleware = {
  async onRequest({ request }) {
    if (request.headers.has(STUDENT_HEADER) || !STUDENT_FLOW.test(new URL(request.url).pathname)) {
      return request;
    }
    const identity = loadLearnerIdentity();
    if (identity) request.headers.set(STUDENT_HEADER, identity.resumeToken);
    return request;
  },
};

/**
 * Build a client against an explicit origin.
 *
 * The application uses the `api` singleton below. This factory exists so tests can
 * supply an absolute base URL: the browser resolves the relative one used in
 * production against the current page, which jsdom will not do.
 */
export function createApiClient(baseUrl: string) {
  const client = createClient<paths>({ baseUrl });
  client.use(acceptJson, courseHeader, studentToken);
  return client;
}

export const api = createApiClient(API_BASE_URL);

/** What `openapi-fetch` hands back: exactly one of `data` or `error` is set. */
type Result<T> = { data?: T; error?: unknown; response: Response };

function toApiError(status: number, body: unknown): ApiError {
  if (
    typeof body === "object" &&
    body !== null &&
    "error" in body &&
    typeof (body as ApiErrorBody).error === "object"
  ) {
    const { code, message, detail } = (body as ApiErrorBody).error;
    return new ApiError(status, code, message, detail);
  }
  // FastAPI's own request validation (422) uses `{"detail": [...]}`, which never
  // reaches the application handlers.
  if (typeof body === "object" && body !== null && "detail" in body) {
    return new ApiError(
      status,
      "validation_error",
      "The request was rejected as invalid.",
      JSON.stringify((body as { detail: unknown }).detail),
    );
  }
  return new ApiError(status, "unknown_error", `The API returned HTTP ${status}.`);
}

/**
 * Turn an `openapi-fetch` result into a value or a thrown `ApiError`.
 *
 * TanStack Query treats a rejected promise as the error state, so unwrapping here
 * keeps every caller free of `if (error)` branches.
 */
export async function unwrap<T>(call: Promise<Result<T>>): Promise<T> {
  const { data, error, response } = await call;
  if (error !== undefined || !response.ok) {
    throw toApiError(response.status, error);
  }
  return data as T;
}

/** Plain, JSON-serializable shape of an `ApiError`'s fields. */
export interface ApiErrorLike {
  status: number;
  code: string;
  message: string;
  detail?: string;
  isUpstream: boolean;
  isNotImplemented: boolean;
}

/**
 * Reads an `ApiError`'s fields whether `error` is a real instance (thrown and
 * caught in the same module) or a plain object with the same shape.
 *
 * A server component that catches an `ApiError` and passes it as a prop into a
 * "use client" component loses the subclass along the way -- React's server/client
 * boundary serializes props, and a custom `Error` subclass does not survive that
 * trip as itself, so `error instanceof ApiError` comes back false on the client
 * even for a real API error. Server components should call this in their catch
 * block and pass the plain result down instead of the raw error (see
 * `app/questions/[question_id]/page.tsx`); `QueryError` calls it again so the same
 * rendering works whether the error was thrown directly in the browser or crossed
 * the server/client boundary first.
 */
export function readApiError(error: unknown): ApiErrorLike | null {
  if (error instanceof ApiError) {
    return {
      status: error.status,
      code: error.code,
      message: error.message,
      detail: error.detail,
      isUpstream: error.isUpstream,
      isNotImplemented: error.isNotImplemented,
    };
  }
  if (
    typeof error === "object" &&
    error !== null &&
    "status" in error &&
    "code" in error &&
    "message" in error &&
    typeof (error as { status: unknown }).status === "number" &&
    typeof (error as { code: unknown }).code === "string" &&
    typeof (error as { message: unknown }).message === "string"
  ) {
    const status = (error as { status: number }).status;
    const detail = (error as { detail?: unknown }).detail;
    return {
      status,
      code: (error as { code: string }).code,
      message: (error as { message: string }).message,
      detail: typeof detail === "string" ? detail : undefined,
      isUpstream: status === 502,
      isNotImplemented: status === 501,
    };
  }
  return null;
}

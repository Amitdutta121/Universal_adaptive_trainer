import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { RootModeGate } from "./root-mode-gate";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace, push: vi.fn() }) }));

const server = vi.hoisted(() => ({
  /** `null` stands for a backend from before header auth: `/api/auth/mode` is a 404. */
  mode: "header" as "header" | "password" | null,
  role: "professor" as "professor" | "student",
}));

vi.mock("@/lib/api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/client")>();
  const ok = (data: unknown) => ({ data, response: new Response(null) });
  const GET = async (path: string) => {
    if (path === "/api/auth/mode") {
      if (server.mode === null) {
        return {
          error: { error: { code: "not_found", message: "Not found" } },
          response: new Response(null, { status: 404 }),
        };
      }
      return ok({ mode: server.mode, logout_url: null });
    }
    if (path === "/api/auth/whoami") {
      return ok({ role: server.role, email: "x@unr.edu", name: "X", external_id: "u" });
    }
    throw new Error(`unexpected GET ${path}`);
  };
  return { ...actual, api: { GET } };
});

function renderRoot() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return render(
    <RootModeGate>
      <h1>Landing</h1>
    </RootModeGate>,
    { wrapper },
  );
}

beforeEach(() => {
  replace.mockClear();
  server.mode = "header";
  server.role = "professor";
});

describe("root page in header mode", () => {
  it("sends a professor to /courses without showing the landing page", async () => {
    renderRoot();
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/courses"));
    expect(screen.queryByText("Landing")).not.toBeInTheDocument();
  });

  it("sends a student to /students", async () => {
    server.role = "student";
    renderRoot();
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/students"));
    expect(screen.queryByText("Landing")).not.toBeInTheDocument();
  });
});

describe("root page in password mode", () => {
  it("shows the landing page and does not redirect", async () => {
    server.mode = "password";
    renderRoot();
    await waitFor(() => expect(screen.getByText("Landing")).toBeVisible());
    expect(replace).not.toHaveBeenCalled();
  });

  it("treats a backend without the mode route as password mode", async () => {
    server.mode = null;
    renderRoot();
    await waitFor(() => expect(screen.getByText("Landing")).toBeVisible());
    expect(replace).not.toHaveBeenCalled();
  });
});

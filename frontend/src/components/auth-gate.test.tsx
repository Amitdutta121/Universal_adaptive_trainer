import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { pageReload, RELOAD_WINDOW_MS, reloadForReauth } from "@/lib/api/auth";
import { AuthGate } from "./auth-gate";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace, push: vi.fn() }) }));

/** `/api/auth/mode` and `/api/auth/me` as the test sets them. */
const server = vi.hoisted(() => ({
  mode: "header" as "header" | "password",
  me: { status: 401, code: "unauthorized" } as { status: number; code?: string },
}));

vi.mock("@/lib/api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/client")>();
  const GET = async (path: string) => {
    if (path === "/api/auth/mode") {
      return { data: { mode: server.mode, logout_url: null }, response: new Response(null) };
    }
    if (path === "/api/auth/me") {
      if (server.me.status === 200) {
        return { data: { email: "prof@unr.edu" }, response: new Response(null) };
      }
      return {
        error: { error: { code: server.me.code, message: "No." } },
        response: new Response(null, { status: server.me.status }),
      };
    }
    throw new Error(`unexpected GET ${path}`);
  };
  return { ...actual, api: { GET } };
});

function renderGate() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return render(<AuthGate>console</AuthGate>, { wrapper });
}

let reload: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  window.sessionStorage.clear();
  replace.mockClear();
  reload = vi.spyOn(pageReload, "run").mockImplementation(() => {});
  server.mode = "header";
  server.me = { status: 401, code: "unauthorized" };
});

afterEach(() => {
  reload.mockRestore();
});

describe("reloadForReauth", () => {
  it("reloads at most once per window", () => {
    expect(reloadForReauth(1_000_000)).toBe(true);
    expect(reloadForReauth(1_000_000 + RELOAD_WINDOW_MS - 1)).toBe(false);
    expect(reload).toHaveBeenCalledTimes(1);
    expect(reloadForReauth(1_000_000 + RELOAD_WINDOW_MS)).toBe(true);
    expect(reload).toHaveBeenCalledTimes(2);
  });
});

describe("AuthGate in header mode", () => {
  it("reloads on a 401 instead of showing the login page", async () => {
    renderGate();
    await waitFor(() => expect(reload).toHaveBeenCalledTimes(1));
    expect(replace).not.toHaveBeenCalled();
    expect(screen.queryByText("console")).not.toBeInTheDocument();
  });

  it("does not reload again within the window, and shows the error instead", async () => {
    renderGate();
    await waitFor(() => expect(reload).toHaveBeenCalledTimes(1));
    // The reloaded page answers 401 again straight away.
    renderGate();
    expect(await screen.findByText("No.")).toBeInTheDocument();
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it("sends a student (403 not_professor) to /students", async () => {
    server.me = { status: 403, code: "not_professor" };
    renderGate();
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/students"));
    expect(reload).not.toHaveBeenCalled();
  });

  it("renders the console for a professor", async () => {
    server.me = { status: 200 };
    renderGate();
    expect(await screen.findByText("console")).toBeInTheDocument();
  });
});

describe("AuthGate in password mode", () => {
  it("still redirects a 401 to the login page", async () => {
    server.mode = "password";
    renderGate();
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/login"));
    expect(reload).not.toHaveBeenCalled();
  });
});

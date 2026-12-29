import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { StudyResetScreen, StudyScreen } from "./study-screen";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace, push: vi.fn() }) }));
// Every study quiz has one topic (id 1) with questions. The post-test (quiz 11) is published
// unless a test closes it: an unpublished quiz is not found on the student link.
const quizzes = vi.hoisted(() => ({ posttestPublished: true }));
vi.mock("@/lib/api/quizzes", () => ({
  useStudentQuiz: (quizId: number) =>
    quizId === 11 && !quizzes.posttestPublished
      ? { isSuccess: false, isPending: false, isError: true, data: undefined }
      : {
          isSuccess: true,
          isPending: false,
          isError: false,
          data: { topics: [{ id: 1, question_count: 1 }] },
        },
}));

type Participant = {
  code: string;
  username: string;
  email: string;
  arm: "adaptive" | "static";
  steps: Record<string, boolean>;
  password: string;
};

/** A stand-in for `/api/study/{course_id}/*`: accounts, one cookie login, step progress. */
const server = vi.hoisted(() => ({
  accounts: [] as Participant[],
  loggedIn: null as Participant | null,
  nextArm: "static" as "adaptive" | "static",
  /** Steps a new account starts with, to reach a later step without completing the earlier ones. */
  signupSteps: {} as Record<string, boolean>,
  /** Addresses a reset link was asked for. */
  forgotten: [] as string[],
  /** `/api/auth/mode`; password mode answers 404 here, as a backend from before header auth. */
  authMode: "password" as "password" | "header",
}));

vi.mock("@/lib/api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/client")>();
  const ok = (data: unknown, status = 200) => ({ data, response: new Response(null, { status }) });
  const fail = (status: number, code: string, message: string) => ({
    error: { error: { code, message } },
    response: new Response(null, { status }),
  });
  const out = ({ password: _password, ...rest }: Participant) => ({ ...rest });
  const handle = (method: string, path: string, init: { body?: unknown; params?: unknown }) => {
    const body = (init.body ?? {}) as Record<string, string>;
    if (path === "/api/auth/mode") {
      return server.authMode === "header"
        ? ok({ mode: "header", logout_url: "https://gateway.test/logout" })
        : fail(404, "not_found", "Not found");
    }
    const route = path.replace("/api/study/{course_id}/", "");
    if (route === "join" && server.authMode === "header") {
      const account: Participant = {
        code: "P-00000001",
        username: "jdoe",
        email: "jdoe@unr.edu",
        arm: server.nextArm,
        steps: {},
        password: "",
      };
      server.accounts.push(account);
      server.loggedIn = account;
      return ok(out(account), 201);
    }
    if (route === "signup") {
      if (server.accounts.some((a) => a.username === body.username.toLowerCase())) {
        return fail(409, "study_account_exists", "That username is already taken.");
      }
      const account: Participant = {
        code: `P-${String(server.accounts.length + 1).padStart(8, "0")}`,
        username: body.username.toLowerCase(),
        email: body.email.toLowerCase(),
        arm: server.nextArm,
        steps: { ...server.signupSteps },
        password: body.password,
      };
      server.accounts.push(account);
      server.loggedIn = account;
      return ok(out(account), 201);
    }
    if (route === "password/forgot") {
      server.forgotten.push(body.email);
      return ok(null, 202);
    }
    if (route === "password/reset") {
      const account = server.accounts[0];
      if (body.token !== "good-token" || !account) {
        return fail(
          400,
          "study_reset_link_invalid",
          "This reset link has expired or was already used. Ask for a new one.",
        );
      }
      account.password = body.password;
      server.loggedIn = account;
      return ok(out(account));
    }
    if (route === "login") {
      const login = body.login.toLowerCase();
      const account = server.accounts.find(
        (a) => (a.username === login || a.email === login) && a.password === body.password,
      );
      if (!account) {
        return fail(401, "study_bad_credentials", "Incorrect username, email or password.");
      }
      server.loggedIn = account;
      return ok(out(account));
    }
    if (route === "logout") {
      server.loggedIn = null;
      return ok(null, 204);
    }
    if (!server.loggedIn) return fail(401, "study_login_required", "Log in to continue the study.");
    if (route === "me") return ok(out(server.loggedIn));
    if (route === "steps/{step}" && method === "PUT") {
      const step = (init.params as { path: { step: string } }).path.step;
      server.loggedIn.steps = { ...server.loggedIn.steps, [step]: true };
      return ok(out(server.loggedIn));
    }
    throw new Error(`unexpected ${method} ${path}`);
  };
  const call =
    (method: string) =>
    async (path: string, init: { body?: unknown } = {}) =>
      handle(method, path, init);
  return { ...actual, api: { GET: call("GET"), POST: call("POST"), PUT: call("PUT") } };
});

function renderScreen(props: { courseId: number; completed?: string } = { courseId: 27 }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return render(<StudyScreen {...props} />, { wrapper });
}

function renderReset(token: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return render(<StudyResetScreen courseId={27} token={token} />, { wrapper });
}

function completeQuiz(quizId: number) {
  window.localStorage.setItem(
    `quiz-progress:v3:${quizId}`,
    JSON.stringify({ 1: { answers: { 5: {} }, total: 1, completed: true } }),
  );
}

async function signUp(username = "ada_l") {
  fireEvent.mouseDown(await screen.findByRole("tab", { name: "Create account" }));
  fireEvent.change(await screen.findByLabelText("Username"), { target: { value: username } });
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: `${username}@school.edu` } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "study-pass-1" } });
  fireEvent.change(screen.getByLabelText("Confirm password"), {
    target: { value: "study-pass-1" },
  });
  fireEvent.click(screen.getByRole("button", { name: /Create account/ }));
  await screen.findByText("Your study steps");
}

function addAccount(account: Partial<Participant> & { code: string; username: string }) {
  const full: Participant = {
    email: `${account.username}@school.edu`,
    arm: "static",
    steps: {},
    password: "whatever-12",
    ...account,
  };
  server.accounts.push(full);
  return full;
}

beforeEach(() => {
  replace.mockReset();
  window.localStorage.clear();
  server.accounts = [];
  server.loggedIn = null;
  server.nextArm = "static";
  server.signupSteps = {};
  server.forgotten = [];
  server.authMode = "password";
  quizzes.posttestPublished = true;
});

describe("StudyScreen in header mode", () => {
  it("offers Join instead of the account forms, then shows the steps", async () => {
    server.authMode = "header";
    renderScreen();
    const join = await screen.findByRole("button", { name: /Join the study/ });
    expect(screen.queryByRole("tab", { name: "Create account" })).toBeNull();
    expect(screen.queryByRole("tab", { name: "Log in" })).toBeNull();
    expect(screen.queryByLabelText("Password")).toBeNull();
    expect(screen.queryByText(/Forgot/)).toBeNull();

    fireEvent.click(join);
    expect(await screen.findByText("Your study steps")).toBeTruthy();
    expect(server.loggedIn?.username).toBe("jdoe");
    // Log out goes to the gateway, not the study's own logout.
    expect(screen.getByRole("button", { name: /Log out/ })).toBeTruthy();
  });
});

describe("StudyScreen", () => {
  it("asks a logged-out visitor to create an account or log in", async () => {
    renderScreen();
    expect(await screen.findByText("Join the Python learning study")).toBeTruthy();
    expect(screen.queryByText("Your study steps")).toBeNull();
  });

  it("checks the signup fields before sending them", async () => {
    renderScreen();
    fireEvent.mouseDown(await screen.findByRole("tab", { name: "Create account" }));
    fireEvent.change(await screen.findByLabelText("Username"), { target: { value: "a b" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "nope" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "short" } });
    fireEvent.click(screen.getByRole("button", { name: /Create account/ }));
    expect(screen.getByText("3–32 letters, digits, dots, dashes or underscores.")).toBeTruthy();
    expect(screen.getByText("Enter a valid email address.")).toBeTruthy();
    expect(screen.getByText("At least 8 characters.")).toBeTruthy();
    expect(screen.getByText("The passwords do not match.")).toBeTruthy();
    expect(server.accounts).toHaveLength(0);
  });

  it("locks a step until every step before it is done", async () => {
    renderScreen();
    await signUp();
    expect(screen.getByRole("link", { name: /Open consent form/ })).toBeTruthy();
    expect(screen.queryByRole("link", { name: /Start pre-test/ })).toBeNull();
    expect(screen.queryByRole("link", { name: /Open practice/ })).toBeNull();
    expect(screen.getAllByText("Finish the previous step first.")).toHaveLength(5);
  });

  it("signs up with the server's arm, logs out, and logs back in by email", async () => {
    server.signupSteps = { consent: true, demographics: true, pretest: true };
    renderScreen();
    await signUp();
    expect(screen.getByText(/ada_l/)).toBeTruthy();
    expect(screen.getByText("P-00000001")).toBeTruthy();
    expect(screen.getByRole("link", { name: /Open practice/ }).getAttribute("href")).toBe(
      "/students/quiz/27/9",
    );

    fireEvent.click(screen.getByRole("button", { name: /Log out/ }));
    expect(await screen.findByText("Join the Python learning study")).toBeTruthy();

    fireEvent.mouseDown(screen.getByRole("tab", { name: "Log in" }));
    fireEvent.change(await screen.findByLabelText("Username or email"), {
      target: { value: "ADA_L@school.edu" },
    });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "wrong-pass" } });
    fireEvent.click(screen.getByRole("button", { name: /^Log in/ }));
    expect(await screen.findByText("Incorrect username, email or password.")).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "study-pass-1" } });
    fireEvent.click(screen.getByRole("button", { name: /^Log in/ }));
    expect(await screen.findByText("Your study steps")).toBeTruthy();
    expect(screen.getByText("P-00000001")).toBeTruthy();
  });

  it("shows a taken username", async () => {
    addAccount({ code: "P-1", username: "ada_l" });
    renderScreen();
    fireEvent.mouseDown(await screen.findByRole("tab", { name: "Create account" }));
    fireEvent.change(await screen.findByLabelText("Username"), { target: { value: "ada_l" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "ada@school.edu" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "study-pass-1" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "study-pass-1" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Create account/ }));
    expect(await screen.findByText("That username is already taken.")).toBeTruthy();
  });

  it("sends the adaptive arm to the classroom", async () => {
    server.nextArm = "adaptive";
    server.signupSteps = { consent: true, demographics: true, pretest: true };
    renderScreen();
    await signUp();
    expect(screen.getByRole("link", { name: /Open practice/ }).getAttribute("href")).toBe(
      "/students/join?taxonomy=29&study=27",
    );
  });

  it("links the post-test only while the researcher has it published", async () => {
    server.signupSteps = { consent: true, demographics: true, pretest: true, practice: true };
    const first = renderScreen();
    await signUp();
    expect(screen.getByRole("link", { name: /Start post-test/ }).getAttribute("href")).toBe(
      "/students/quiz/27/11",
    );
    first.unmount();

    quizzes.posttestPublished = false;
    renderScreen();
    expect(await screen.findByText(/The post-test is not open yet/)).toBeTruthy();
    expect(screen.queryByRole("link", { name: /Start post-test/ })).toBeNull();
  });

  it("records a finished quiz and a Qualtrics return on the account", async () => {
    const first = renderScreen();
    await signUp();
    first.unmount();
    // The participant finishes the pre-test and comes back from Qualtrics.
    completeQuiz(10);
    renderScreen({ courseId: 27, completed: "consent" });
    await waitFor(() => expect(server.loggedIn?.steps).toEqual({ consent: true, pretest: true }));
    expect(replace).toHaveBeenCalledWith("/students/study/27");
  });

  it("does not credit a new participant with the previous one's quiz answers", async () => {
    const first = renderScreen();
    await signUp();
    first.unmount();
    completeQuiz(10);

    // Someone else logs in on this browser without the first participant logging out.
    server.loggedIn = addAccount({ code: "P-00000099", username: "bob" });
    renderScreen();
    expect(await screen.findByText("P-00000099")).toBeTruthy();
    expect(window.localStorage.getItem("quiz-progress:v3:10")).toBeNull();
    expect(server.loggedIn.steps).toEqual({});
  });

  it("sends a reset link from the log-in tab", async () => {
    renderScreen();
    fireEvent.mouseDown(await screen.findByRole("tab", { name: "Log in" }));
    fireEvent.click(await screen.findByRole("button", { name: "Forgot password?" }));
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "nope" } });
    fireEvent.click(screen.getByRole("button", { name: /Send reset link/ }));
    expect(screen.getByText("Enter a valid email address.")).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Email"), { target: { value: " ada@school.edu " } });
    fireEvent.click(screen.getByRole("button", { name: /Send reset link/ }));
    expect(await screen.findByText(/a reset link\s+is on its way/)).toBeTruthy();
    expect(server.forgotten).toEqual(["ada@school.edu"]);

    fireEvent.click(screen.getByRole("button", { name: "Back to log in" }));
    expect(screen.getByLabelText("Username or email")).toBeTruthy();
  });

  it("sets a new password from the emailed link and logs the participant in", async () => {
    addAccount({ code: "P-1", username: "ada_l" });
    renderReset("good-token");
    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "short" } });
    fireEvent.click(screen.getByRole("button", { name: /Save password/ }));
    expect(screen.getByText("At least 8 characters.")).toBeTruthy();

    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "new-pass-123" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "new-pass-12" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Save password/ }));
    expect(screen.getByText("The passwords do not match.")).toBeTruthy();
    expect(server.accounts[0]?.password).toBe("whatever-12");

    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "new-pass-123" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Save password/ }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/students/study/27"));
    expect(server.accounts[0]?.password).toBe("new-pass-123");
    expect(server.loggedIn?.username).toBe("ada_l");
  });

  it("explains a used or expired reset link and offers a new one", async () => {
    addAccount({ code: "P-1", username: "ada_l" });
    renderReset("old-token");
    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "new-pass-123" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "new-pass-123" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Save password/ }));
    expect(await screen.findByText(/This reset link has expired/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Ask for a new link" }).getAttribute("href")).toBe(
      "/students/study/27",
    );
    expect(replace).not.toHaveBeenCalled();
  });

  it("offers a skip on the quiz steps only in development", async () => {
    server.signupSteps = { consent: true, demographics: true };
    vi.stubEnv("NODE_ENV", "development");
    try {
      renderScreen();
      await signUp();
      expect(screen.getAllByRole("button", { name: "Skip" })).toHaveLength(1); // Pre-test.
      fireEvent.click(screen.getByRole("button", { name: "Skip" }));
      await waitFor(() => expect(server.loggedIn?.steps.pretest).toBe(true));
      expect(await screen.findByRole("link", { name: /Open practice/ })).toBeTruthy();
    } finally {
      vi.unstubAllEnvs();
    }
  });

  it("shows no skip outside development", async () => {
    server.signupSteps = { consent: true, demographics: true };
    renderScreen();
    await signUp();
    expect(screen.queryByRole("button", { name: "Skip" })).toBeNull();
  });

  it("explains a course without a study", () => {
    renderScreen({ courseId: 5 });
    expect(screen.getByText("There is no study for this course")).toBeTruthy();
  });
});

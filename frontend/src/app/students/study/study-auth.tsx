"use client";

/** Log in to, or create, a study account (ADR-090). Shown on the study page while logged out. */

import { ArrowLeft, ArrowRight, CircleCheck } from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ReactNode, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { readApiError } from "@/lib/api/client";
import {
  useStudyForgotPassword,
  useStudyLogin,
  useStudyResetPassword,
  useStudySignup,
} from "@/lib/api/study";
import { LOOKS_LIKE_EMAIL } from "./study-progress";

const USERNAME = /^[a-zA-Z0-9_.-]{3,32}$/;
const MIN_PASSWORD = 8;
const MISMATCH = "The passwords do not match.";

function Field({
  id,
  label,
  error,
  aside,
  children,
}: {
  id: string;
  label: string;
  error?: string | null;
  /** Shown at the right end of the label row. */
  aside?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-3">
        <label className="font-medium text-sm" htmlFor={id}>
          {label}
        </label>
        {aside}
      </div>
      {children}
      {error ? (
        <p id={`${id}-error`} className="text-destructive text-sm">
          {error}
        </p>
      ) : null}
    </div>
  );
}

function FormError({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <p role="alert" className="text-destructive text-sm">
      {readApiError(error)?.message ?? "Something went wrong. Try again."}
    </p>
  );
}

const SUBMIT = "h-10 w-full rounded-full";

const TEXT_LINK =
  "font-medium text-[rgb(31_96_89)] text-sm underline-offset-4 hover:underline focus-visible:underline";

function ForgotPasswordForm({ courseId, onBack }: { courseId: number; onBack: () => void }) {
  const forgot = useStudyForgotPassword(courseId);
  const [email, setEmail] = useState("");
  const [touched, setTouched] = useState(false);
  const error = LOOKS_LIKE_EMAIL.test(email.trim()) ? null : "Enter a valid email address.";

  if (forgot.isSuccess) {
    return (
      <div className="space-y-4">
        <div role="status" className="flex gap-3 text-sm">
          <CircleCheck className="mt-0.5 size-4 shrink-0 text-emerald-700" />
          <p>
            If an account uses <span className="font-medium">{email.trim()}</span>, a reset link is
            on its way. It works for one hour.
          </p>
        </div>
        <button type="button" className={TEXT_LINK} onClick={onBack}>
          Back to log in
        </button>
      </div>
    );
  }

  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        setTouched(true);
        if (!error) forgot.mutate(email.trim());
      }}
    >
      <Field id="study-forgot-email" label="Email" error={touched ? error : null}>
        <Input
          id="study-forgot-email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          maxLength={320}
          placeholder="you@school.edu"
          aria-invalid={Boolean(touched && error)}
        />
      </Field>
      <FormError error={forgot.error} />
      <Button type="submit" className={SUBMIT} disabled={forgot.isPending}>
        Send reset link
        <ArrowRight />
      </Button>
      <button type="button" className={TEXT_LINK} onClick={onBack}>
        <ArrowLeft className="mr-1 inline size-3.5" />
        Back to log in
      </button>
    </form>
  );
}

function LoginForm({ courseId }: { courseId: number }) {
  const login = useStudyLogin(courseId);
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [forgotten, setForgotten] = useState(false);
  const ready = identifier.trim().length > 0 && password.length > 0;

  if (forgotten)
    return <ForgotPasswordForm courseId={courseId} onBack={() => setForgotten(false)} />;

  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        if (ready) login.mutate({ login: identifier.trim(), password });
      }}
    >
      <Field id="study-login" label="Username or email">
        <Input
          id="study-login"
          autoComplete="username"
          value={identifier}
          onChange={(event) => setIdentifier(event.target.value)}
          maxLength={320}
        />
      </Field>
      <Field
        id="study-login-password"
        label="Password"
        aside={
          <button type="button" className={TEXT_LINK} onClick={() => setForgotten(true)}>
            Forgot password?
          </button>
        }
      >
        <Input
          id="study-login-password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          maxLength={128}
        />
      </Field>
      <FormError error={login.error} />
      <Button type="submit" className={SUBMIT} disabled={login.isPending}>
        Log in
        <ArrowRight />
      </Button>
    </form>
  );
}

function SignupForm({ courseId }: { courseId: number }) {
  const signup = useStudySignup(courseId);
  const [values, setValues] = useState({
    username: "",
    email: "",
    password: "",
    confirm: "",
  });
  const [touched, setTouched] = useState(false);
  const set = (field: keyof typeof values) => (event: React.ChangeEvent<HTMLInputElement>) =>
    setValues((current) => ({ ...current, [field]: event.target.value }));

  const errors = {
    username: USERNAME.test(values.username.trim())
      ? null
      : "3–32 letters, digits, dots, dashes or underscores.",
    email: LOOKS_LIKE_EMAIL.test(values.email.trim()) ? null : "Enter a valid email address.",
    password:
      values.password.length >= MIN_PASSWORD ? null : `At least ${MIN_PASSWORD} characters.`,
    confirm: values.confirm === values.password ? null : MISMATCH,
  };
  const ready = Object.values(errors).every((error) => error === null);
  const shown = (field: keyof typeof errors) => (touched ? errors[field] : null);

  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        setTouched(true);
        if (!ready) return;
        signup.mutate({
          username: values.username.trim(),
          email: values.email.trim(),
          password: values.password,
        });
      }}
    >
      <Field id="study-username" label="Username" error={shown("username")}>
        <Input
          id="study-username"
          autoComplete="username"
          value={values.username}
          onChange={set("username")}
          maxLength={32}
          aria-invalid={Boolean(shown("username"))}
        />
      </Field>
      <Field id="study-email" label="Email" error={shown("email")}>
        <Input
          id="study-email"
          type="email"
          autoComplete="email"
          value={values.email}
          onChange={set("email")}
          maxLength={320}
          placeholder="you@school.edu"
          aria-invalid={Boolean(shown("email"))}
        />
      </Field>
      <Field id="study-password" label="Password" error={shown("password")}>
        <Input
          id="study-password"
          type="password"
          autoComplete="new-password"
          value={values.password}
          onChange={set("password")}
          maxLength={128}
          aria-invalid={Boolean(shown("password"))}
        />
      </Field>
      <Field id="study-password-confirm" label="Confirm password" error={shown("confirm")}>
        <Input
          id="study-password-confirm"
          type="password"
          autoComplete="new-password"
          value={values.confirm}
          onChange={set("confirm")}
          maxLength={128}
          aria-invalid={Boolean(shown("confirm"))}
        />
      </Field>
      <FormError error={signup.error} />
      <Button type="submit" className={SUBMIT} disabled={(touched && !ready) || signup.isPending}>
        Create account
        <ArrowRight />
      </Button>
    </form>
  );
}

/** The page the emailed reset link opens (`app/auth/email.py`). A reset logs the participant in. */
export function StudyResetPassword({
  courseId,
  token,
  cardClassName,
}: {
  courseId: number;
  token: string;
  cardClassName: string;
}) {
  const router = useRouter();
  const reset = useStudyResetPassword(courseId);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [touched, setTouched] = useState(false);
  const error = password.length >= MIN_PASSWORD ? null : `At least ${MIN_PASSWORD} characters.`;
  const confirmError = confirm === password ? null : MISMATCH;
  const studyHref = `/students/study/${courseId}` as Route;

  return (
    <Card className={cardClassName}>
      <CardContent className="space-y-4 py-1">
        {token ? (
          <form
            noValidate
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              setTouched(true);
              if (error || confirmError) return;
              reset.mutate({ token, password }, { onSuccess: () => router.replace(studyHref) });
            }}
          >
            <Field id="study-new-password" label="New password" error={touched ? error : null}>
              <Input
                id="study-new-password"
                type="password"
                autoComplete="new-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                maxLength={128}
                aria-invalid={Boolean(touched && error)}
              />
            </Field>
            <Field
              id="study-new-password-confirm"
              label="Confirm password"
              error={touched ? confirmError : null}
            >
              <Input
                id="study-new-password-confirm"
                type="password"
                autoComplete="new-password"
                value={confirm}
                onChange={(event) => setConfirm(event.target.value)}
                maxLength={128}
                aria-invalid={Boolean(touched && confirmError)}
              />
            </Field>
            <FormError error={reset.error} />
            <Button type="submit" className={SUBMIT} disabled={reset.isPending || reset.isSuccess}>
              Save password
              <ArrowRight />
            </Button>
          </form>
        ) : (
          <p role="alert" className="text-destructive text-sm">
            This link is incomplete. Open the link from the email again.
          </p>
        )}
        {reset.isError || !token ? (
          <Link href={studyHref} className={TEXT_LINK}>
            Ask for a new link
          </Link>
        ) : null}
      </CardContent>
    </Card>
  );
}

export function StudyAuth({
  courseId,
  cardClassName,
}: {
  courseId: number;
  cardClassName: string;
}) {
  const [tab, setTab] = useState<"login" | "signup">("signup");
  return (
    <Card className={cardClassName}>
      <CardContent className="py-1">
        <Tabs value={tab} onValueChange={(value) => setTab(value as "login" | "signup")}>
          <TabsList className="mb-6 grid w-full grid-cols-2">
            <TabsTrigger value="login">Log in</TabsTrigger>
            <TabsTrigger value="signup">Create account</TabsTrigger>
          </TabsList>
          <TabsContent value="signup">
            <SignupForm courseId={courseId} />
          </TabsContent>
          <TabsContent value="login">
            <LoginForm courseId={courseId} />
          </TabsContent>
        </Tabs>
      </CardContent>
    </Card>
  );
}

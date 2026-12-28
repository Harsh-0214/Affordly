"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { ApiError, api, logIn, messageFrom, type Schemas } from "@/lib/api";
import { useForget } from "@/lib/hooks";
import { matchColour } from "@/lib/theme";
import { Button } from "./ui/button";
import { ErrorNote } from "./ui/feedback";
import { TextField } from "./ui/field";

export function AccountForm({ mode }: { mode: "login" | "signup" }) {
  const router = useRouter();
  const forget = useForget();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | Error>();
  const isSignup = mode === "signup";
  const fields = error instanceof ApiError ? error.fields : {};

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email"));
    const password = String(form.get("password"));
    setBusy(true);
    setError(undefined);
    try {
      if (isSignup) await api("/auth/register", "POST", { email, password });
      await logIn(email, password);
      await forget();
      if (isSignup) {
        const time_zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
        await api("/me", "PATCH", { time_zone });
      }
      if (!isSignup) matchColour((await api<Schemas["Me"]>("/me")).app_colour);
      router.push(isSignup ? "/import" : "/overview");
    } catch (caught) {
      setError(caught as Error);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="stagger space-y-5">
      <h1 className="mb-8 text-4xl">{isSignup ? "Create your account" : "Log in"}</h1>
      {error && <ErrorNote>{messageFrom(error)}</ErrorNote>}
      <TextField
        label="Email"
        name="email"
        type="email"
        autoComplete="email"
        required
        error={fields.email && "Enter a full email address, such as name@example.com."}
      />
      <TextField
        label="Password"
        name="password"
        type="password"
        autoComplete={isSignup ? "new-password" : "current-password"}
        required
        minLength={isSignup ? 10 : undefined}
        hint={
          isSignup &&
          "At least 10 characters. Keep it somewhere safe, because we cannot reset it for you yet."
        }
        error={fields.password}
      />
      <Button type="submit" busy={busy} className="w-full">
        {isSignup ? "Create account" : "Log in"}
      </Button>
      <p>
        {isSignup ? "Already have an account? " : "New here? "}
        <Link
          className="font-bold underline underline-offset-4"
          href={isSignup ? "/login" : "/signup"}
        >
          {isSignup ? "Log in" : "Create an account"}
        </Link>
      </p>
    </form>
  );
}

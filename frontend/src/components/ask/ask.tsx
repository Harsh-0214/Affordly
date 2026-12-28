"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { type FormEvent, useRef, useState } from "react";
import { apiLines, messageFrom, type Schemas } from "@/lib/api";
import { parseMoney } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { LearnLink } from "../learn/learn-link";
import { ProfileForm } from "../profile-form";
import { Button, buttonClass } from "../ui/button";
import { EmptyState, ErrorNote } from "../ui/feedback";
import { MoneyField, TextField } from "../ui/field";
import { Disclaimer, PageHeader, Panel } from "../ui/page";
import { Progress, ReplyPanel } from "./reply";

type Line = Schemas["AskProgress"] | Schemas["AskNeedsDetails"] | Schemas["AskReply"];
type Question = Schemas["AskQuestion"];

const EXAMPLES = [
  "Can I buy $249 AirPods and still reach my goals on time?",
  "How much can I safely spend before payday?",
  "What bills are coming up in the next two weeks?",
  "How much do I have left over each month?",
];

const PARTS = ["pay", "payday", "cash"] as const;

export function Ask() {
  const { data: me } = useApi<Schemas["Me"]>("/me");
  const profile = useApi<Schemas["ProfileRead"]>("/profile");
  const [question, setQuestion] = useState(useSearchParams().get("question")?.slice(0, 300) ?? "");
  const [asked, setAsked] = useState<Question>();
  const [tools, setTools] = useState<string[]>([]);
  const [reply, setReply] = useState<Exclude<Line, Schemas["AskProgress"]>>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [priceError, setPriceError] = useState<string>();
  const input = useRef<HTMLInputElement>(null);

  async function ask(next: Question) {
    setBusy(true);
    setAsked(next);
    setTools([]);
    setReply(undefined);
    setError(undefined);
    setPriceError(undefined);
    let answered = false;
    try {
      for await (const line of apiLines<Line>("/ask", next)) {
        if (line.type === "progress") {
          setTools((before) => [...before, line.tool]);
        } else {
          answered = true;
          setReply(line);
        }
      }
      if (!answered) setError("The answer stopped part way. Please try again.");
    } catch (caught) {
      setError(messageFrom(caught));
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!busy) void ask({ question });
  }

  function submitPrice(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cents = parseMoney(String(new FormData(event.currentTarget).get("price")));
    if (!cents) setPriceError("Enter a price such as 900 or 1,249.99.");
    else if (asked) void ask({ ...asked, price_cents: cents });
  }

  function fillIn(example: string) {
    setQuestion(example);
    input.current?.focus();
  }

  const missing = reply?.type === "needs_details" ? reply.missing : [];
  const parts = PARTS.filter((part) => missing.includes(part));

  return (
    <div>
      <PageHeader title="Ask Affordly">
        <p>Ask about your own money in your own words. You can see how each answer was found.</p>
        <LearnLink>For how accounts, taxes and mortgages work, ask in Learn</LearnLink>
      </PageHeader>

      <form
        onSubmit={submit}
        className="on-night animate-rise rounded-md bg-linear-to-br from-night to-night-soft p-6 text-white sm:p-8"
      >
        <TextField
          label="Your question"
          ref={input}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          minLength={3}
          maxLength={300}
          autoComplete="off"
          required
        />
        <Button type="submit" busy={busy} className="mt-5 w-full sm:w-auto">
          {busy ? "Working it out" : "Ask"}
        </Button>
        {me?.ai_available && me.ai_enabled && (
          <p className="mt-4 text-sm">
            We send Anthropic your question, and the figures and names the answer needs. Leave out
            anything you want to keep private.
          </p>
        )}
      </form>

      {!asked && (
        <section aria-labelledby="examples" className="mt-6">
          <h2 id="examples" className="card-title">
            Try one of these
          </h2>
          <ul className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {EXAMPLES.map((example) => (
              <li key={example}>
                <button
                  type="button"
                  onClick={() => fillIn(example)}
                  className="h-full min-h-12 w-full rounded-sm bg-surface px-4 py-3 text-left transition-colors hover:bg-tint"
                >
                  {example}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div aria-live="polite" className="mt-6 space-y-6">
        {busy && <Progress tools={tools} />}
        {error && (
          <div className="space-y-4">
            <ErrorNote>{error}</ErrorNote>
            {asked && (
              <Button look="secondary" onClick={() => ask(asked)}>
                Try again
              </Button>
            )}
          </div>
        )}
        {missing.includes("spending") ? (
          <EmptyState
            title="First we need to see your spending"
            action={
              <Link href="/import" className={buttonClass()}>
                Import statements
              </Link>
            }
          >
            <p>One bank statement is enough to start. Then come back and ask again.</p>
          </EmptyState>
        ) : (
          parts.length > 0 &&
          profile.data && (
            <Panel title="A few details to answer this">
              <ProfileForm
                key={parts.join()}
                profile={profile.data}
                parts={[...parts]}
                submitLabel="Save and get my answer"
                onSaved={() => {
                  if (asked) void ask(asked);
                }}
              />
            </Panel>
          )
        )}
        {reply?.type === "reply" && asked && <ReplyPanel question={asked.question} reply={reply} />}
        {reply?.type === "reply" && reply.status === "needs_price" && (
          <form onSubmit={submitPrice} className="animate-rise rounded-md bg-surface p-5 sm:p-7">
            <MoneyField label="Price" name="price" error={priceError} required />
            <Button type="submit" className="mt-5 w-full sm:w-auto">
              Ask with this price
            </Button>
          </form>
        )}
      </div>
      <Disclaimer />
    </div>
  );
}

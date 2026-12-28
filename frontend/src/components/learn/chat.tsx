"use client";

import Link from "next/link";
import { type FormEvent, useEffect, useRef, useState } from "react";
import useSWR from "swr";
import { api, messageFrom, type Schemas } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { Button, buttonClass } from "../ui/button";
import { ErrorNote } from "../ui/feedback";
import { TextField } from "../ui/field";
import { Icon } from "../ui/icon";
import { earlierTurns, listOf, type Turn } from "./turns";

type Reply = Schemas["ChatReply"];

const WHY_LESSON: Record<Schemas["WhyBuiltIn"], string> = {
  ai_off: "Straight from our lessons, because the AI helper is off.",
  ai_not_set_up: "Straight from our lessons. The AI helper is not set up here yet.",
  ai_failed: "Straight from our lessons, because the AI did not come back with a usable answer.",
};

function Footnote({ reply }: { reply: Reply }) {
  if (reply.why_built_in) {
    return (
      <p>
        {WHY_LESSON[reply.why_built_in]}{" "}
        {reply.why_built_in === "ai_off" && (
          <Link href="/settings" className="font-semibold underline underline-offset-4">
            Turn it on for any question
          </Link>
        )}
      </p>
    );
  }
  if (reply.status !== "answered") return null;
  return reply.unchecked.length > 0 ? (
    <p>
      Written by AI. <strong>Double-check {listOf(reply.unchecked)}</strong> before you act on it,
      because it is not in our checked lessons.
    </p>
  ) : (
    <p>Written by AI, so check anything important.</p>
  );
}

function Answer({ question, reply }: { question: string; reply: Reply }) {
  return (
    <div className="mt-3 animate-rise">
      <div className="rounded-sm rounded-tl-none bg-well px-4 py-3 break-words">
        <span className="sr-only">Affordly says: </span>
        <div className="space-y-3">
          {reply.text.split(/\n+/).map((paragraph, index) => (
            <p key={index}>{paragraph}</p>
          ))}
        </div>
        {reply.status === "own_money" && (
          <Link
            href={`/ask?question=${encodeURIComponent(question.slice(0, 300))}`}
            className={buttonClass("primary", "mt-4")}
          >
            Take it to Ask Affordly
          </Link>
        )}
        {reply.lessons.length > 0 && (
          <ul className="mt-3 flex flex-wrap gap-2">
            {reply.lessons.map(({ id, title }) => (
              <li key={id}>
                <Link
                  href={`/learn/${id}`}
                  className="inline-flex min-h-11 items-center gap-2 rounded-full bg-surface px-4 text-sm font-semibold transition-colors hover:bg-tint"
                >
                  <Icon name="learn" className="size-4 text-accent" />
                  Lesson: {title}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="mt-2 px-1 text-sm text-ink-soft">
        <Footnote reply={reply} />
      </div>
    </div>
  );
}

/** Any money question. What was said lives in memory only, and goes when the person logs out. */
export function Chat({ examples }: { examples: string[] }) {
  const { data: me } = useApi<Schemas["Me"]>("/me");
  const { data: turns = [], mutate } = useSWR<Turn[]>("learn-chat", null);
  const [question, setQuestion] = useState("");
  const [waiting, setWaiting] = useState<string>();
  const [failed, setFailed] = useState<{ question: string; message: string }>();
  const input = useRef<HTMLInputElement>(null);
  const log = useRef<HTMLDivElement>(null);
  const asksClaude = me?.ai_available && me.ai_enabled;

  // Bring the newest question to the top of the chat, without moving the page.
  useEffect(() => {
    const box = log.current;
    const last = box?.querySelector<HTMLElement>("li:last-child");
    if (box && last) box.scrollTop = last.offsetTop - box.offsetTop;
  }, [turns.length, waiting]);

  async function ask(asked: string) {
    setWaiting(asked);
    setFailed(undefined);
    setQuestion("");
    try {
      const reply = await api<Reply>("/learn/chat", "POST", {
        question: asked,
        earlier: earlierTurns(turns),
      });
      await mutate((before = []) => [...before, { question: asked, reply }], {
        revalidate: false,
      });
    } catch (caught) {
      setFailed({ question: asked, message: messageFrom(caught) });
    } finally {
      setWaiting(undefined);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!waiting) void ask(question.trim());
  }

  function startAgain() {
    void mutate([], { revalidate: false });
    setFailed(undefined);
    input.current?.focus();
  }

  const open = waiting ?? failed?.question;
  const isEmpty = turns.length === 0 && !open;
  return (
    <section
      aria-labelledby="chat-title"
      className="flex animate-rise flex-col rounded-md bg-surface p-5 xl:max-h-[calc(100dvh-2.5rem)]"
    >
      <div className="flex min-h-11 items-center justify-between gap-3">
        <h2 id="chat-title" className="flex items-center gap-2.5 card-title">
          <Icon name="ask" className="size-6 text-accent" />
          Ask me anything money
        </h2>
        {turns.length > 0 && (
          <button
            type="button"
            onClick={startAgain}
            className="min-h-11 shrink-0 px-2 text-sm font-semibold underline decoration-line-strong underline-offset-4 hover:decoration-ink"
          >
            Clear
          </button>
        )}
      </div>

      {isEmpty ? (
        <div className="mt-2">
          <p className="text-ink-soft">
            There are no silly questions here. Banks have heard them all, and so have we.
          </p>
          <ul aria-label="Questions to try" className="mt-4 grid gap-2">
            {examples.map((example) => (
              <li key={example}>
                <button
                  type="button"
                  onClick={() => ask(example)}
                  className="min-h-11 w-full rounded-sm bg-tint px-4 py-2.5 text-left font-semibold transition-colors hover:bg-tint-deep"
                >
                  {example}
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <div
          ref={log}
          role="log"
          aria-label="Chat"
          tabIndex={0}
          className="mt-3 min-h-0 overflow-y-auto overscroll-contain xl:grow"
        >
          <ol className="space-y-6">
            {turns.map((turn, index) => (
              <li key={index}>
                <Asked>{turn.question}</Asked>
                <Answer question={turn.question} reply={turn.reply} />
              </li>
            ))}
            {open && (
              <li>
                <Asked>{open}</Asked>
                {waiting ? (
                  <p className="mt-3 flex items-center gap-3 text-ink-soft">
                    <span
                      aria-hidden
                      className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent"
                    />
                    Thinking it over
                  </p>
                ) : (
                  <div className="mt-3 space-y-3">
                    <ErrorNote>{failed?.message}</ErrorNote>
                    <Button look="secondary" onClick={() => ask(open)}>
                      Try again
                    </Button>
                  </div>
                )}
              </li>
            )}
          </ol>
        </div>
      )}

      <form onSubmit={submit} className="mt-5">
        <TextField
          label="Your money question"
          ref={input}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          minLength={3}
          maxLength={500}
          autoComplete="off"
          required
        />
        <Button type="submit" busy={waiting !== undefined} className="mt-3 w-full">
          Send
        </Button>
        <p className="mt-3 text-sm text-ink-soft">
          {asksClaude
            ? "We send Anthropic what you type in this chat, and nothing from your accounts. Leave out anything private."
            : "General information, not financial advice."}
        </p>
      </form>
    </section>
  );
}

function Asked({ children }: { children: string }) {
  return (
    <p className="ml-auto w-fit max-w-[88%] rounded-sm rounded-br-none bg-action px-4 py-2.5 break-words text-on-action">
      <span className="sr-only">You asked: </span>
      {children}
    </p>
  );
}

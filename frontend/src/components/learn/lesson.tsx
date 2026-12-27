"use client";

import Link from "next/link";
import type { Schemas } from "@/lib/api";
import { longDate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { buttonClass } from "../ui/button";
import { EmptyState, LoadFailed, Loading } from "../ui/feedback";
import { Icon } from "../ui/icon";
import { Disclaimer, Panel } from "../ui/page";
import { Chat } from "./chat";

type Lesson = Schemas["LessonRead"];

function Numbers({ numbers }: { numbers: Lesson["numbers"] }) {
  if (numbers.length === 0) return null;
  return (
    <dl className="on-night animate-rise divide-y divide-white/15 rounded-md bg-night px-6 py-2 text-white sm:px-8">
      {numbers.map(({ label, value }) => (
        <div
          key={label}
          className="flex flex-col gap-x-8 gap-y-1 py-4 sm:flex-row sm:items-baseline sm:justify-between"
        >
          <dt className="text-white/80">{label}</dt>
          <dd className="figure text-xl font-semibold text-balance text-marker sm:max-w-[55%] sm:text-right">
            {value}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function Sources({ lesson, learn }: { lesson: Lesson; learn: Schemas["LearnRead"] }) {
  return (
    <section aria-labelledby="sources" className="text-sm">
      <h2 id="sources" className="text-base">
        Where this comes from
      </h2>
      <p className="mt-1 max-w-prose text-ink-soft">
        Last checked {longDate(learn.last_verified)}. {learn.how_verified}
      </p>
      <ul className="mt-2 flex flex-wrap gap-x-5">
        {lesson.sources.map(({ name, url }) => (
          <li key={url}>
            <a
              href={url}
              target="_blank"
              rel="noreferrer"
              className="inline-block py-1.5 underline underline-offset-4"
            >
              {name}
              <span className="sr-only">, opens a new tab</span>
            </a>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function LessonPage({ id }: { id: string }) {
  const { data, error, mutate } = useApi<Schemas["LearnRead"]>("/learn");
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="the lesson" />;
  const place = data.lessons.findIndex((lesson) => lesson.id === id);
  const lesson = data.lessons[place];
  if (!lesson) {
    return (
      <>
        <h1 className="sr-only">Learn</h1>
        <EmptyState
          title="We don't have that lesson"
          action={
            <Link href="/learn" className={buttonClass()}>
              See all lessons
            </Link>
          }
        >
          <p>It may have moved, or never existed. Happens to the best of us.</p>
        </EmptyState>
      </>
    );
  }
  const next = data.lessons[(place + 1) % data.lessons.length]!;
  return (
    <>
      <Link
        href="/learn"
        className="mb-4 inline-flex min-h-11 items-center gap-1.5 font-semibold text-ink-soft transition-colors hover:text-ink"
      >
        <Icon name="left" />
        All lessons
      </Link>
      <header className="mb-7 animate-rise">
        <h1 className="text-4xl sm:text-5xl">{lesson.title}</h1>
        <p className="mt-3 max-w-prose text-xl text-accent">{lesson.hook}</p>
      </header>
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_24rem]">
        <div className="min-w-0 space-y-6">
          <p className="max-w-prose text-lg">{lesson.summary}</p>
          <Numbers numbers={lesson.numbers} />
          <Panel title="Good questions">
            <div className="divide-y divide-line min-[120rem]:grid min-[120rem]:grid-cols-2 min-[120rem]:gap-x-12 min-[120rem]:divide-y-0">
              {lesson.questions.map(({ question, answer }) => (
                <div
                  key={question}
                  className="py-5 first:pt-0 last:pb-0 min-[120rem]:py-3 min-[120rem]:first:pt-3"
                >
                  <h3 className="text-lg">{question}</h3>
                  <p className="mt-1.5 max-w-prose">{answer}</p>
                </div>
              ))}
            </div>
          </Panel>
          <Panel title="Smart moves" className="bg-tint">
            <ul className="grid gap-x-12 gap-y-5 min-[120rem]:grid-cols-2">
              {lesson.moves.map(({ title, text }) => (
                <li key={title} className="flex gap-3.5">
                  <Icon name="tip" className="mt-0.5 size-5 text-accent" />
                  <div>
                    <h3 className="text-base">{title}</h3>
                    <p className="mt-0.5 max-w-prose">{text}</p>
                  </div>
                </li>
              ))}
            </ul>
          </Panel>
          <Panel title="Don't get caught by">
            <ul className="space-y-4">
              {lesson.traps.map((trap) => (
                <li key={trap} className="flex gap-3.5">
                  <Icon name="alert" className="mt-0.5 size-5 text-wait" />
                  <p className="max-w-prose">{trap}</p>
                </li>
              ))}
            </ul>
          </Panel>
          <Sources lesson={lesson} learn={data} />
        </div>
        <div className="xl:sticky xl:top-5">
          <Chat examples={lesson.questions.slice(0, 2).map(({ question }) => question)} />
        </div>
      </div>
      <Link href={`/learn/${next.id}`} className={buttonClass("secondary", "mt-8")}>
        Next: {next.title}
        <Icon name="arrow" />
      </Link>
      <Disclaimer />
    </>
  );
}

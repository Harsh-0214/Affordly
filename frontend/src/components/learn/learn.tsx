"use client";

import Link from "next/link";
import { useState } from "react";
import type { Schemas } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { Button } from "../ui/button";
import { LoadFailed, Loading } from "../ui/feedback";
import { Icon, type IconName } from "../ui/icon";
import { Disclaimer, PageHeader } from "../ui/page";
import { Chat } from "./chat";

type Lesson = Schemas["LessonRead"];

const GROUPS = [
  { id: "start", title: "Start here" },
  { id: "accounts", title: "Accounts" },
  { id: "home", title: "Buying a home" },
  { id: "taxes", title: "Taxes" },
  { id: "everyday", title: "Everyday money" },
];

const ICONS: Record<string, IconName> = {
  "next-dollar": "arrow",
  tfsa: "savings",
  fhsa: "house",
  rrsp: "clock",
  resp: "learn",
  savings: "accounts",
  taxable: "invest",
  mortgages: "file",
  "first-home": "house",
  "tax-basics": "scale",
  "tax-savers": "check",
  credit: "overview",
  debt: "card",
  "emergency-fund": "afford",
};

const EXAMPLES = [
  "Should I pick a TFSA or an RRSP?",
  "How do mortgages work?",
  "What tax credits do people miss?",
];

function QuickTips({ tips }: { tips: Schemas["QuickTipRead"][] }) {
  const [place, setPlace] = useState(0);
  const tip = tips[place % tips.length];
  if (!tip) return null;
  return (
    <section
      aria-labelledby="quick-tip"
      className="on-slab animate-rise rounded-md bg-slab p-6 text-on-slab sm:p-8"
    >
      <h2 id="quick-tip" className="flex items-center gap-2 text-base">
        <Icon name="tip" />
        Quick tip
      </h2>
      <p
        key={place}
        aria-live="polite"
        className="mt-3 max-w-prose animate-fade text-xl font-semibold text-pretty sm:min-h-24 sm:text-2xl"
      >
        {tip.text}
      </p>
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <Link
          href={`/learn/${tip.lesson}`}
          className="inline-flex min-h-11 items-center rounded-full bg-on-slab px-6 py-2 font-semibold text-white transition-colors hover:bg-on-slab-soft"
        >
          Tell me more
        </Link>
        {tips.length > 1 && (
          <Button look="secondary" onClick={() => setPlace(place + 1)}>
            Another tip
          </Button>
        )}
      </div>
    </section>
  );
}

function LessonRow({ lesson }: { lesson: Lesson }) {
  return (
    <li>
      <Link
        href={`/learn/${lesson.id}`}
        className="group flex items-center gap-4 rounded-sm px-3 py-3.5 transition-colors hover:bg-tint"
      >
        <span className="flex size-11 shrink-0 items-center justify-center rounded-sm bg-tint text-accent transition-colors group-hover:bg-tint-deep">
          <Icon name={ICONS[lesson.id] ?? "learn"} />
        </span>
        <span className="min-w-0 grow">
          <span className="block font-semibold">{lesson.title}</span>
          <span className="block text-sm text-ink-soft">{lesson.hook}</span>
        </span>
        <Icon
          name="right"
          className="size-5 text-ink-soft transition-transform duration-200 ease-glide group-hover:translate-x-1"
        />
      </Link>
    </li>
  );
}

export function Learn() {
  const { data, error, mutate } = useApi<Schemas["LearnRead"]>("/learn");
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="the lessons" />;
  return (
    <>
      <PageHeader title="Money, minus the jargon">
        <p>
          Short lessons on Canadian accounts, homes and taxes, with the perfectly legal tricks
          nobody told you about. Still stuck? Ask in the chat.
        </p>
      </PageHeader>
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_24rem]">
        <div className="xl:sticky xl:top-5 xl:order-2">
          <Chat examples={EXAMPLES} />
        </div>
        <div className="min-w-0 space-y-6">
          <QuickTips tips={data.tips} />
          <div className="rounded-md bg-surface p-3 sm:p-5">
            {GROUPS.map((group) => (
              <section key={group.id} aria-labelledby={`group-${group.id}`} className="pt-4 pb-2">
                <h2 id={`group-${group.id}`} className="px-3 pb-2 card-title">
                  {group.title}
                </h2>
                <ul className="grid gap-x-4 md:grid-cols-2 min-[120rem]:grid-cols-3">
                  {data.lessons
                    .filter((lesson) => lesson.group === group.id)
                    .map((lesson) => (
                      <LessonRow key={lesson.id} lesson={lesson} />
                    ))}
                </ul>
              </section>
            ))}
          </div>
        </div>
      </div>
      <Disclaimer />
    </>
  );
}

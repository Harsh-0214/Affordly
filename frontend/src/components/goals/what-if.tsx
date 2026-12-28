"use client";

import Link from "next/link";
import { useId, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, monthAndYear, plural, today } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { monthAfter, monthsToCover } from "@/lib/what-if";
import { Button } from "../ui/button";
import { ErrorNote, SuccessNote } from "../ui/feedback";
import { SelectField } from "../ui/field";
import { Panel } from "../ui/page";

type Goal = Schemas["GoalRead"];

const STEP = 500;
const EARN_STEP = 2_500;
const MOST_EXTRA_PAY = 100_000;

function Slider({
  label,
  about,
  value,
  max,
  step,
  sign,
  onChange,
}: {
  label: string;
  about: string;
  value: number;
  max: number;
  step: number;
  sign: "-" | "+";
  onChange: (cents: number) => void;
}) {
  const id = useId();
  const amount = money(value, { round: true });
  return (
    <div>
      <div className="flex items-baseline justify-between gap-4">
        <label htmlFor={id} className="min-w-0 font-semibold break-words">
          {label}
        </label>
        <output htmlFor={id} className={`figure font-bold ${value > 0 ? "text-go" : ""}`}>
          {value > 0 && sign}
          {amount}
        </output>
      </div>
      <input
        id={id}
        type="range"
        min={0}
        max={max}
        step={step}
        value={value}
        aria-valuetext={`${amount} a month`}
        onChange={({ target }) => onChange(Number(target.value))}
        className="block h-11 w-full cursor-pointer accent-accent"
      />
      <p className="text-sm text-ink-soft">{about}</p>
    </div>
  );
}

function outcome(goal: Goal, extra: number): { when: string; change: string } {
  const now = monthsToCover(goal.remaining_cents, goal.monthly_cents);
  const then = monthsToCover(goal.remaining_cents, goal.monthly_cents + extra);
  const when = then === null ? "Not in sight yet" : monthAndYear(monthAfter(today(), then));
  if (extra === 0) return { when, change: "Drag a slider and watch this date." };
  if (then === null) return { when, change: "Every bit helps, but this one needs a bigger push." };
  if (now === null) return { when, change: "It has a date now. That is a plan!" };
  if (now === then) return { when, change: "The same month, so nudge it a little more." };
  return { when, change: `${plural(now - then, "month")} sooner. Look at you go!` };
}

/** Spend less here, earn more there, and see what it does to a goal. Nothing is saved until asked. */
export function WhatIf({ list }: { list: Schemas["GoalList"] }) {
  const { label } = useCategories();
  const { run, busy, error } = useAction();
  const open = list.goals.filter((goal) => goal.remaining_cents > 0);
  const [goalId, setGoalId] = useState<string>();
  const [less, setLess] = useState<Record<string, number>>({});
  const [more, setMore] = useState(0);
  const [saved, setSaved] = useState<{ text: string; category?: string }>();
  const goal = open.find(({ id }) => id === goalId) ?? open[0];
  if (!goal) return null;
  const cuts = list.could_trim.map(({ category }) => ({ category, cents: less[category] ?? 0 }));
  const extra = more + cuts.reduce((sum, { cents }) => sum + cents, 0);
  const { when, change } = outcome(goal, extra);
  const monthly = goal.monthly_cents + extra;
  const touch = (set: () => void) => {
    setSaved(undefined);
    set();
  };

  async function keep() {
    const { name, target_cents, saved_cents, deadline } = goal!;
    const biggest = cuts.reduce((top, cut) => (cut.cents > top.cents ? cut : top), {
      category: "",
      cents: 0,
    });
    const done = await run(() =>
      api(`/goals/${goal!.id}`, "PUT", {
        name,
        target_cents,
        saved_cents,
        monthly_cents: monthly,
        deadline,
      } satisfies Schemas["GoalInput"]),
    );
    if (!done) return;
    setLess({});
    setMore(0);
    setSaved({
      text: `It is the plan now: ${money(monthly)} a month for ${name}.`,
      category: biggest.category || undefined,
    });
  }

  return (
    <Panel title="What if?" className="mt-8">
      <p className="-mt-2 mb-6 max-w-prose text-ink-soft">
        Spend a little less, or earn a little more, and see what it does to a goal. Just playing:
        nothing changes until you say so.
      </p>
      <div className="grid gap-x-10 gap-y-8 xl:grid-cols-[2fr_1fr]">
        <div className="grid content-start gap-x-10 gap-y-6 md:grid-cols-2">
          {list.could_trim.map(({ category, usual_cents: usual }) => (
            <Slider
              key={category}
              label={`Less on ${label(category).toLowerCase()}`}
              about={`of the ${money(usual, { round: true })} you usually spend in a month`}
              value={less[category] ?? 0}
              max={Math.floor(usual / STEP) * STEP}
              step={STEP}
              sign="-"
              onChange={(cents) => touch(() => setLess({ ...less, [category]: cents }))}
            />
          ))}
          <Slider
            label="Earn more"
            about="a month after tax: a raise, a side job, that box of old video games"
            value={more}
            max={MOST_EXTRA_PAY}
            step={EARN_STEP}
            sign="+"
            onChange={(cents) => touch(() => setMore(cents))}
          />
        </div>
        <div className="on-slab flex flex-col rounded-md bg-slab p-5 text-on-slab sm:p-7">
          {open.length > 1 ? (
            <div className="text-ink [&_label]:text-on-slab">
              <SelectField
                label="Put it toward"
                value={goal.id}
                onChange={({ target }) => touch(() => setGoalId(target.value))}
              >
                {open.map(({ id, name }) => (
                  <option key={id} value={id}>
                    {name}
                  </option>
                ))}
              </SelectField>
            </div>
          ) : (
            <p className="font-semibold break-words">{goal.name}</p>
          )}
          <div aria-live="polite" className="mt-6">
            <p className="text-on-slab-soft">You get there</p>
            <p className="display text-4xl leading-tight sm:text-5xl">{when}</p>
            <p className="mt-2 font-semibold">{change}</p>
            <p className="mt-1 text-on-slab-soft">
              With {money(monthly, { round: true })} a month
              {extra > 0 && `, ${money(extra, { round: true })} more than now`}.
            </p>
          </div>
          {extra > 0 && (
            <Button className="mt-6 self-start" busy={busy} onClick={keep}>
              Make it the plan
            </Button>
          )}
        </div>
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
      {saved && (
        <div className="mt-5">
          <SuccessNote>
            {saved.text}{" "}
            {saved.category && (
              <Link
                href={`/budget?limit=${saved.category}`}
                className="font-bold underline underline-offset-4"
              >
                Now set a limit for {label(saved.category).toLowerCase()}
              </Link>
            )}
          </SuccessNote>
        </div>
      )}
    </Panel>
  );
}

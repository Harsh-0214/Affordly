"use client";

import { useState } from "react";
import type { Schemas } from "@/lib/api";
import { money } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Button } from "../ui/button";
import { EmptyState, LoadFailed, Loading } from "../ui/feedback";
import { Disclaimer, PageHeader, Panel } from "../ui/page";
import { ChallengePanel } from "./challenges";
import { GoalForm, type GoalStart } from "./goal-form";
import { GoalItem } from "./goal-item";
import { WhatIf } from "./what-if";

function MonthlyCheck({ list }: { list: Schemas["GoalList"] }) {
  const {
    monthly_total_cents: total,
    monthly_available_cents: available,
    house_monthly_cents: house,
  } = list;
  if (total === 0) return null;
  const planned = (
    <>
      <strong className="figure text-ink">{money(total)}</strong> a month
      {house > 0 && ` (${money(house)} of it for a house)`}
    </>
  );
  if (list.has_no_pay_for_now) {
    return (
      <p>
        You plan to set aside {planned}. Pausing your goals while you&apos;re between jobs is
        completely fine: set the monthly amount to 0, and they will wait for you.
      </p>
    );
  }
  if (available === null) return <p>You plan to set aside {planned}.</p>;
  if (total <= available) {
    return (
      <p>
        You plan to set aside {planned}. Your usual spending leaves {money(available)}, so this
        fits.
      </p>
    );
  }
  return (
    <p className="rounded-sm bg-stop-pale px-4 py-3 text-base text-ink">
      You plan to set aside {planned}, but your usual spending leaves{" "}
      {available > 0 ? `only ${money(available)}` : "nothing"}. Lower an amount or trim your budget,
      or these dates will slip.
    </p>
  );
}

const ROUND_TO = 5_000;

/** Ready-made goals, sized by what a month really costs this person. */
function ideas(list: Schemas["GoalList"]): { title: string; about: string; start: GoalStart }[] {
  const { usual_month_cents: month, monthly_available_cents: spare } = list;
  // Half of what is left over, so there is still some for fun.
  const monthly_cents = spare && spare > 2_000 ? Math.floor(spare / 1_000) * 500 : undefined;
  const cushion = (months: number) => Math.ceil(((month ?? 0) * months) / ROUND_TO) * ROUND_TO;
  const funds = month
    ? [
        {
          title: "One month of breathing room",
          about: `${money(cushion(1), { round: true })}, what a usual month costs you. The best first goal there is.`,
          start: { name: "Breathing room", target_cents: cushion(1), monthly_cents },
        },
        {
          title: "Rainy day fund",
          about: `${money(cushion(3), { round: true })}, or three months. Lost job? Broken car? You've got you.`,
          start: { name: "Rainy day fund", target_cents: cushion(3), monthly_cents },
        },
      ]
    : [];
  return [
    ...funds,
    {
      title: "A trip",
      about: "Pay for it before you pack, and come home to photos and no bill.",
      start: { name: "Trip", monthly_cents },
    },
  ];
}

export function Goals() {
  const { data, error, mutate } = useApi<Schemas["GoalList"]>("/goals");
  const [adding, setAdding] = useState<GoalStart>();
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your goals" />;
  const form = adding && (
    <div className="mb-6">
      <Panel title="New goal">
        <GoalForm start={adding} close={() => setAdding(undefined)} />
      </Panel>
    </div>
  );
  return (
    <div>
      <div className="flex flex-wrap items-start justify-between gap-x-6">
        <PageHeader title="Savings goals">
          <MonthlyCheck list={data} />
        </PageHeader>
        {data.goals.length > 0 && !adding && (
          <Button className="mb-6" onClick={() => setAdding({})}>
            Add a goal
          </Button>
        )}
      </div>
      {form}
      {data.goals.length === 0 && !adding && (
        <EmptyState
          title="What are you saving for?"
          action={<Button onClick={() => setAdding({})}>Add your first goal</Button>}
        >
          <p>
            Tell us the amount and we work out how much a month it takes and when you get there. Not
            sure? Start with one of these.
          </p>
          <ul className="mt-5 grid gap-3 text-ink md:grid-cols-3">
            {ideas(data).map(({ title, about, start }) => (
              <li key={title}>
                <button
                  type="button"
                  onClick={() => setAdding(start)}
                  className="h-full w-full rounded-sm bg-tint p-4 text-left transition-colors hover:bg-tint-deep"
                >
                  <span className="block font-semibold">{title}</span>
                  <span className="mt-1 block text-sm">{about}</span>
                </button>
              </li>
            ))}
          </ul>
        </EmptyState>
      )}
      <ul className="stagger grid items-start gap-5 grid-cols-[repeat(auto-fit,minmax(min(100%,27rem),1fr))]">
        {data.goals.map((goal) => (
          <GoalItem key={goal.id} goal={goal} />
        ))}
      </ul>
      <p className="mt-8 max-w-prose text-sm text-ink-soft">
        Dates assume you set aside the same amount every month, starting now, with no interest.
      </p>
      <WhatIf list={data} />
      <ChallengePanel goals={data.goals} />
      <Disclaimer />
    </div>
  );
}

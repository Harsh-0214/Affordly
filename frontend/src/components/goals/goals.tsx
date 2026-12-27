"use client";

import { useState } from "react";
import type { Schemas } from "@/lib/api";
import { money } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Button } from "../ui/button";
import { EmptyState, LoadFailed, Loading } from "../ui/feedback";
import { Disclaimer, PageHeader, Panel } from "../ui/page";
import { GoalForm } from "./goal-form";
import { GoalItem } from "./goal-item";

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

export function Goals() {
  const { data, error, mutate } = useApi<Schemas["GoalList"]>("/goals");
  const [adding, setAdding] = useState(false);
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your goals" />;
  const form = adding && (
    <div className="mb-6">
      <Panel title="New goal">
        <GoalForm close={() => setAdding(false)} />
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
          <Button className="mb-6" onClick={() => setAdding(true)}>
            Add a goal
          </Button>
        )}
      </div>
      {form}
      {data.goals.length === 0 && !adding && (
        <EmptyState
          title="What are you saving for?"
          action={<Button onClick={() => setAdding(true)}>Add your first goal</Button>}
        >
          <p>
            A trip, a rainy day fund, a new laptop. Tell us the amount and we work out how much a
            month it takes and when you get there.
          </p>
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
      <Disclaimer />
    </div>
  );
}

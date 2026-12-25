"use client";

import { type FormEvent, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { longDate, money, monthAndYear, parseMoney } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { Button } from "../ui/button";
import { ErrorNote } from "../ui/feedback";
import { MoneyField } from "../ui/field";
import { GoalForm } from "./goal-form";

type Goal = Schemas["GoalRead"];

/** A runway seen from above. The painted part is how far along you are. */
export function RunwayStrip({ percent }: { percent: number }) {
  return (
    <div aria-hidden className="relative h-9 overflow-hidden rounded-sm bg-tarmac">
      <div className="centreline absolute inset-x-3 inset-y-0 text-line-strong" />
      <div className="absolute inset-y-0 left-0 bg-sign" style={{ width: `${percent}%` }} />
    </div>
  );
}

function outlook(goal: Goal): string {
  const by = goal.deadline ? longDate(goal.deadline) : "";
  const done = goal.projected_date ? monthAndYear(goal.projected_date) : "";
  const needed = money(goal.required_monthly_cents ?? 0);
  switch (goal.status) {
    case "done":
      return "You did it. This goal is fully saved.";
    case "overdue":
      return `The date you picked, ${by}, has passed. Pick a new one to see a plan.`;
    case "no_plan":
      return goal.deadline
        ? `Set aside ${needed} a month to be ready by ${by}.`
        : "Set a monthly amount to see when you will get there.";
    case "behind":
      return goal.deadline
        ? `At this pace you get there in ${done || "more than 50 years"}, after ${by}. You need ${needed} a month to make it.`
        : "At this pace it would take more than 50 years. Try a bigger monthly amount.";
    case "on_track":
      return goal.deadline
        ? `On track. You get there in ${done}, in time for ${by}. You need at least ${needed} a month.`
        : `You get there in ${done}.`;
  }
}

function DepositForm({ goal, close }: { goal: Goal; close: () => void }) {
  const { run, busy, error } = useAction();
  const [problem, setProblem] = useState<string>();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const amount = parseMoney(String(new FormData(event.currentTarget).get("amount")));
    if (!amount) {
      setProblem("Enter an amount such as 50 or 50.25.");
      return;
    }
    const change = () => api(`/goals/${goal.id}/deposits`, "POST", { amount_cents: amount });
    if (await run(change)) close();
  }

  return (
    <form onSubmit={submit} className="max-w-sm space-y-3">
      <MoneyField
        label={`How much did you put toward ${goal.name}?`}
        name="amount"
        error={problem}
        autoFocus
      />
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="flex gap-3">
        <Button type="submit" busy={busy}>
          Add it
        </Button>
        <Button look="quiet" onClick={close}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function DeleteConfirm({ goal, close }: { goal: Goal; close: () => void }) {
  const { run, busy, error } = useAction();
  return (
    <div role="group" aria-label={`Delete ${goal.name}`} className="space-y-3">
      <p>Delete this goal? Your transactions stay as they are.</p>
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="flex gap-3">
        <Button
          look="danger"
          busy={busy}
          onClick={() => run(() => api(`/goals/${goal.id}`, "DELETE"))}
          autoFocus
        >
          Delete goal
        </Button>
        <Button look="quiet" onClick={close}>
          Keep it
        </Button>
      </div>
    </div>
  );
}

export function GoalItem({ goal }: { goal: Goal }) {
  const [panel, setPanel] = useState<"deposit" | "edit" | "delete">();
  const close = () => setPanel(undefined);
  return (
    <li className="rounded-md bg-paper p-5 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <h2 className="min-w-0 text-lg break-words">{goal.name}</h2>
        <p>
          <span className="figure font-bold">{money(goal.saved_cents)}</span> of{" "}
          <span className="figure">{money(goal.target_cents)}</span>
        </p>
      </div>
      <div className="mt-3">
        <RunwayStrip percent={goal.percent} />
      </div>
      <p className="mt-3">
        <span className="sr-only">{goal.percent}% saved. </span>
        {outlook(goal)}
      </p>
      <div className="mt-4">
        {panel === "deposit" ? (
          <DepositForm goal={goal} close={close} />
        ) : panel === "edit" ? (
          <GoalForm goal={goal} close={close} />
        ) : panel === "delete" ? (
          <DeleteConfirm goal={goal} close={close} />
        ) : (
          <div className="flex flex-wrap items-center gap-x-1 gap-y-2">
            {goal.status !== "done" && (
              <Button
                look="secondary"
                className="mr-3"
                aria-label={`Add money to ${goal.name}`}
                onClick={() => setPanel("deposit")}
              >
                Add money
              </Button>
            )}
            <Button
              look="quiet"
              className="px-3!"
              aria-label={`Edit ${goal.name}`}
              onClick={() => setPanel("edit")}
            >
              Edit
            </Button>
            <Button
              look="quiet"
              className="px-3!"
              aria-label={`Delete ${goal.name}`}
              onClick={() => setPanel("delete")}
            >
              Delete
            </Button>
          </div>
        )}
      </div>
    </li>
  );
}

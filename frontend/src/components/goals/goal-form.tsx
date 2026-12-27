"use client";

import { type FormEvent, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { moneyInputValue, parseMoney } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { Button } from "../ui/button";
import { ErrorNote } from "../ui/feedback";
import { MoneyField, TextField } from "../ui/field";

const MONEY_ERROR = "Enter an amount such as 1,250 or 1250.50.";

/** What to fill in for a goal that does not exist yet. */
export type GoalStart = Partial<
  Pick<Schemas["GoalRead"], "name" | "target_cents" | "monthly_cents">
>;

export function GoalForm({
  goal,
  start = goal,
  close,
}: {
  goal?: Schemas["GoalRead"];
  start?: GoalStart;
  close: () => void;
}) {
  const { run, busy, error } = useAction();
  const [problems, setProblems] = useState<Record<string, string>>({});

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const amount = (name: string) => parseMoney(String(form.get(name)) || "0");
    const target = amount("target");
    const saved = amount("saved");
    const monthly = amount("monthly");
    const found = {
      ...(!target && { target: MONEY_ERROR }),
      ...(saved === null && { saved: MONEY_ERROR }),
      ...(monthly === null && { monthly: MONEY_ERROR }),
    };
    setProblems(found);
    if (!target || saved === null || monthly === null) return;
    const body: Schemas["GoalInput"] = {
      name: String(form.get("name")),
      target_cents: target,
      saved_cents: saved,
      monthly_cents: monthly,
      deadline: String(form.get("deadline")) || null,
    };
    const change = () =>
      goal ? api(`/goals/${goal.id}`, "PUT", body) : api("/goals", "POST", body);
    if (await run(change)) close();
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      <TextField
        label="What are you saving for?"
        name="name"
        maxLength={60}
        defaultValue={start?.name}
        required
        autoFocus
      />
      <div className="grid items-end gap-5 sm:grid-cols-2">
        <MoneyField
          label="How much do you need?"
          name="target"
          defaultValue={moneyInputValue(start?.target_cents)}
          error={problems.target}
          required
        />
        <MoneyField
          label="Saved so far"
          name="saved"
          defaultValue={moneyInputValue(goal?.saved_cents)}
          error={problems.saved}
        />
        <MoneyField
          label="Set aside each month"
          name="monthly"
          defaultValue={moneyInputValue(start?.monthly_cents)}
          error={problems.monthly}
        />
        <TextField
          label="Needed by (optional)"
          name="deadline"
          type="date"
          min="2000-01-01"
          max="2100-01-01"
          defaultValue={goal?.deadline ?? ""}
        />
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" busy={busy}>
          {goal ? "Save changes" : "Add goal"}
        </Button>
        <Button look="quiet" onClick={close}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

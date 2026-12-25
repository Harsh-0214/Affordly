"use client";

import Link from "next/link";
import { type FormEvent, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, moneyInputValue, monthName, parseMoney, plural } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { FREQUENCY_LABELS, ProfileForm } from "./profile-form";
import { Button, buttonClass } from "./ui/button";
import { EmptyState, ErrorNote, LoadFailed, Loading } from "./ui/feedback";
import { MoneyField } from "./ui/field";
import { Disclaimer, PageHeader, Panel } from "./ui/page";
import { ProgressBar } from "./ui/progress";

type BudgetData = Schemas["BudgetRead"];
type Line = Schemas["BudgetLineRead"];

function TargetForm({ line, close }: { line: Line; close: () => void }) {
  const { run, busy, error } = useAction();
  const { label } = useCategories();
  const [problem, setProblem] = useState<string>();
  const path = `/budget/targets/${line.category}`;

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cents = parseMoney(String(new FormData(event.currentTarget).get("target")));
    if (cents === null) {
      setProblem("Enter an amount such as 250 or 250.50.");
      return;
    }
    if (await run(() => api(path, "PUT", { target_cents: cents }))) close();
  }

  async function reset() {
    if (await run(() => api(path, "DELETE"))) close();
  }

  return (
    <form onSubmit={save} className="mt-3 max-w-md space-y-3">
      <MoneyField
        label={`Monthly target for ${label(line.category).toLowerCase()}`}
        name="target"
        hint={`You usually spend ${money(line.typical_cents)}. We suggest ${money(line.suggested_cents, { round: true })}.`}
        defaultValue={moneyInputValue(line.target_cents)}
        error={problem}
        autoFocus
      />
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" busy={busy}>
          Save
        </Button>
        {line.is_custom && (
          <Button look="secondary" busy={busy} onClick={reset}>
            Use our suggestion
          </Button>
        )}
        <Button look="quiet" onClick={close}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function leftText(left: number): string {
  if (left === 0) return "All used";
  const size = Math.abs(left);
  return `${money(size, { round: size >= 100 })} ${left < 0 ? "over" : "left"}`;
}

function BudgetRow({ line }: { line: Line }) {
  const [editing, setEditing] = useState(false);
  const over = line.left_cents < 0;
  const used =
    line.target_cents > 0
      ? Math.min(100, (Math.max(line.spent_cents, 0) / line.target_cents) * 100)
      : line.spent_cents > 0
        ? 100
        : 0;
  const label = useCategories().label(line.category);
  return (
    <li className="py-4">
      <div className="flex items-center justify-between gap-4">
        <div className="min-w-0">
          <h3 className="text-base">{label}</h3>
          <p className="text-sm text-ink-soft">
            <span className="figure font-bold text-ink">{money(line.spent_cents)}</span> of{" "}
            <span className="figure">{money(line.target_cents, { round: true })}</span>
            {line.is_custom && ", your target"}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <p className={`figure text-sm ${over ? "font-bold text-stop" : ""}`}>
            {leftText(line.left_cents)}
          </p>
          <Button
            look="quiet"
            className="-mr-3 px-3! font-normal!"
            aria-expanded={editing}
            aria-label={`Change target for ${label}`}
            onClick={() => setEditing(!editing)}
          >
            Change
          </Button>
        </div>
      </div>
      <div className="mt-2">
        <ProgressBar percent={used} tone={over ? "bg-stop" : undefined} />
      </div>
      {editing && <TargetForm line={line} close={() => setEditing(false)} />}
    </li>
  );
}

function headline({ left_over_cents: left }: BudgetData): string {
  if (left === null) return "Your budget";
  if (left < 0) return `This plan costs ${money(-left, { round: true })} more than you earn`;
  return `This plan leaves you ${money(left, { round: true })} a month`;
}

function Sum({ budget }: { budget: BudgetData }) {
  if (budget.income_cents === null || budget.left_over_cents === null) return null;
  const rows = [
    ["Pay in an average month", budget.income_cents],
    ["Spending targets", -budget.total_target_cents],
    ["Set aside for goals", -budget.saving_cents],
    ["Set aside for scheduled payments", -budget.scheduled_cents],
  ] as const;
  return (
    <dl className="space-y-2">
      {rows
        .filter(([, cents]) => cents !== 0)
        .map(([label, cents]) => (
          <div key={label} className="flex justify-between gap-4">
            <dt>{label}</dt>
            <dd className="figure">{money(cents)}</dd>
          </div>
        ))}
      <div className="flex justify-between gap-4 border-t-2 border-ink pt-2 font-bold">
        <dt>{budget.left_over_cents < 0 ? "Short by" : "Left over"}</dt>
        <dd className="figure">{money(Math.abs(budget.left_over_cents))}</dd>
      </div>
    </dl>
  );
}

function PayPanel({ profile, budget }: { profile: Schemas["ProfileRead"]; budget: BudgetData }) {
  const [editing, setEditing] = useState(false);
  if (editing || profile.monthly_income_cents === null) {
    return (
      <Panel title={editing ? "Change your pay" : "Add your pay to see what is left over"}>
        <ProfileForm
          profile={profile}
          parts={["pay"]}
          submitLabel={editing ? "Save pay" : "Show my budget"}
          onSaved={() => setEditing(false)}
        />
      </Panel>
    );
  }
  return (
    <Panel
      title="How it adds up"
      aside={
        <Button look="quiet" className="px-0! font-normal!" onClick={() => setEditing(true)}>
          Change pay
        </Button>
      }
    >
      <Sum budget={budget} />
      {profile.pay_frequency && (
        <p className="mt-4 text-sm text-ink-soft">
          Based on {money(profile.pay_cents ?? 0)}{" "}
          {FREQUENCY_LABELS[profile.pay_frequency].toLowerCase()}, spread evenly over the year.
          {["weekly", "biweekly"].includes(profile.pay_frequency) &&
            " Some months will bring in less than this and some more."}
        </p>
      )}
    </Panel>
  );
}

export function Budget() {
  const budgetCall = useApi<Schemas["BudgetResponse"]>("/budget");
  const profileCall = useApi<Schemas["ProfileRead"]>("/profile");
  const error = budgetCall.error ?? profileCall.error;
  if (error) {
    return (
      <LoadFailed
        error={error}
        retry={() => Promise.all([budgetCall.mutate(), profileCall.mutate()])}
      />
    );
  }
  if (!budgetCall.data || !profileCall.data) return <Loading what="your budget" />;
  const { budget } = budgetCall.data;
  if (!budget) {
    return (
      <>
        <PageHeader title="Your budget" />
        <EmptyState
          title="We build this from what you really spend"
          action={
            <Link href="/import" className={buttonClass()}>
              Import statements
            </Link>
          }
        >
          <p>
            Import your statements first. Then you get a target for each category, ready to adjust.
          </p>
        </EmptyState>
      </>
    );
  }
  return (
    <>
      <PageHeader title={headline(budget)}>
        <p>
          Targets start from your usual spending
          {budget.typical_months_used > 0
            ? ` over the last ${plural(budget.typical_months_used, "full month")}`
            : ", estimated from only a few weeks"}
          , rounded up to the next $5.
          {budget.is_trimmed &&
            " We trimmed the flexible ones to fit your pay, but never by more than half."}
        </p>
      </PageHeader>
      <div className="stagger grid items-start gap-6 lg:grid-cols-[1fr_1.4fr]">
        <PayPanel profile={profileCall.data} budget={budget} />
        <Panel
          title={`${monthName(budget.month)} so far`}
          aside={
            <p className="text-sm">
              <span className="figure font-bold">{money(budget.total_spent_cents)}</span> of{" "}
              <span className="figure">{money(budget.total_target_cents, { round: true })}</span>
            </p>
          }
        >
          <ul className="divide-y divide-line border-t border-line">
            {budget.lines.map((line) => (
              <BudgetRow key={line.category} line={line} />
            ))}
          </ul>
        </Panel>
      </div>
      <Disclaimer />
    </>
  );
}

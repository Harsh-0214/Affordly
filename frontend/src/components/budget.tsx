"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { type FormEvent, type ReactNode, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, moneyInputValue, monthName, parseMoney, plural } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { ADD_CATEGORY, CategoryDialog, CategoryOptions } from "./category-select";
import { PayNote } from "./pay-note";
import { FREQUENCY_LABELS, ProfileForm } from "./profile-form";
import { Button, buttonClass } from "./ui/button";
import { EmptyState, ErrorNote, LoadFailed, Loading, SuccessNote } from "./ui/feedback";
import { MoneyField, SelectField } from "./ui/field";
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
        label={`Monthly limit for ${label(line.category).toLowerCase()}`}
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

const NEAR = 80;

/** One amount to stay under. Works for any category, spent on before or not. */
function LimitPanel({ lines }: { lines: Line[] }) {
  const { own, label } = useCategories();
  const asked = useSearchParams().get("limit") ?? "";
  const { run, busy, error } = useAction();
  const [category, setCategory] = useState(asked);
  const [amount, setAmount] = useState("");
  const [adding, setAdding] = useState(false);
  const [problems, setProblems] = useState<{ category?: string; amount?: string }>({});
  const [saved, setSaved] = useState<string>();
  const usual = lines.find((line) => line.category === category)?.typical_cents ?? 0;

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaved(undefined);
    const cents = parseMoney(amount);
    setProblems({
      category: category ? undefined : "Pick what to keep an eye on.",
      amount: cents === null ? "Enter an amount such as 100." : undefined,
    });
    if (!category || cents === null) return;
    if (await run(() => api(`/budget/targets/${category}`, "PUT", { target_cents: cents }))) {
      setSaved(
        `Deal! ${label(category)} stays under ${money(cents, { round: cents % 100 === 0 })} a month. We'll give you a nudge when you get close.`,
      );
      setCategory("");
      setAmount("");
    }
  }

  return (
    <Panel title="Set a spending limit">
      <p className="mb-4">
        Pick one thing to keep in check. We&apos;ll give you a heads-up on your overview before you
        reach it.
      </p>
      <form onSubmit={save} noValidate className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2 lg:max-xl:grid-cols-1">
          <SelectField
            label="Keep this under"
            value={category}
            error={problems.category}
            onChange={({ target }) =>
              target.value === ADD_CATEGORY ? setAdding(true) : setCategory(target.value)
            }
          >
            <option value="">Pick a category</option>
            <option value={ADD_CATEGORY}>+ Add your own category</option>
            <CategoryOptions own={own} spendingOnly />
          </SelectField>
          <MoneyField
            label="A month"
            value={amount}
            error={problems.amount}
            onChange={({ target }) => setAmount(target.value)}
          />
        </div>
        {usual > 0 && (
          <p className="text-sm text-ink-soft">
            You usually spend about {money(usual, { round: true })} on this.
          </p>
        )}
        {error && <ErrorNote>{error}</ErrorNote>}
        <Button type="submit" busy={busy}>
          Set limit
        </Button>
        {saved && <SuccessNote>{saved}</SuccessNote>}
      </form>
      {adding && (
        <CategoryDialog
          close={() => setAdding(false)}
          onSaved={({ key }) => {
            setCategory(key);
            setAdding(false);
          }}
        />
      )}
    </Panel>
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
  const near = line.is_custom && !over && used >= NEAR;
  const label = useCategories().label(line.category);
  return (
    <li className="py-4">
      <div className="flex items-center justify-between gap-4">
        <div className="min-w-0">
          <h3 className="text-base">{label}</h3>
          <p className="text-sm text-ink-soft">
            <span className="figure font-bold text-ink">{money(line.spent_cents)}</span> of{" "}
            <span className="figure">{money(line.target_cents, { round: true })}</span>
            {line.is_custom && ", your limit"}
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
            aria-label={`Change limit for ${label}`}
            onClick={() => setEditing(!editing)}
          >
            Change
          </Button>
        </div>
      </div>
      <div className="mt-2">
        <ProgressBar percent={used} tone={over ? "bg-stop" : near ? "bg-wait" : undefined} />
      </div>
      {editing && <TargetForm line={line} close={() => setEditing(false)} />}
    </li>
  );
}

/** A target for "we don't know yet" helps nobody. Sorting it does. */
function UnsortedRow({ line }: { line: Line }) {
  return (
    <li className="flex items-center justify-between gap-4 py-4">
      <div className="min-w-0">
        <h3 className="text-base">Not sorted yet</h3>
        <p className="text-sm text-ink-soft">
          <span className="figure font-bold text-ink">{money(line.spent_cents)}</span> so far, and
          we can’t tell on what
        </p>
      </div>
      <Link href="/sort" className="shrink-0 font-semibold underline underline-offset-4">
        Sort these
      </Link>
    </li>
  );
}

function headline({ left_over_cents: left, income_cents: income }: BudgetData): string {
  if (left === null) return "Your budget";
  if (income === 0) return `A month costs you about ${money(-left, { round: true })}`;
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

/** For someone with no pay right now: how far the money they have goes, with no lecture. */
function MakingItLast({
  profile,
  budget,
  aside,
}: {
  profile: Schemas["ProfileRead"];
  budget: BudgetData;
  aside: ReactNode;
}) {
  const month = budget.total_target_cents + budget.saving_cents + budget.scheduled_cents;
  const cash = profile.accounts_cash_cents ?? profile.cash_cents;
  const months = cash !== null && month > 0 ? Math.floor(cash / month) : 0;
  const rows = [
    ["Spending targets", budget.total_target_cents],
    ["Set aside for goals", budget.saving_cents],
    ["Set aside for scheduled payments", budget.scheduled_cents],
  ] as const;
  return (
    <Panel title="Making it last" aside={aside}>
      <p className="mb-5">
        No regular pay right now? That&apos;s okay. Here is what a month takes, so you can plan with
        what you have.
      </p>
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
          <dt>A month in all</dt>
          <dd className="figure">{money(month)}</dd>
        </div>
      </dl>
      <p className="mt-5 rounded-sm bg-tint px-4 py-3">
        {cash === null ? (
          <>
            <Link href="/accounts" className="font-semibold underline underline-offset-4">
              Add your balances
            </Link>{" "}
            and we&apos;ll show how many months they cover.
          </>
        ) : months > 0 ? (
          <>
            The {money(cash, { round: true })} you have to spend covers{" "}
            <strong>about {plural(months, "month")}</strong> like this.
          </>
        ) : (
          "Money is a bit tight this month. Look after the essentials first, and let the rest wait its turn."
        )}
      </p>
      {budget.saving_cents > 0 && (
        <p className="mt-4 text-sm text-ink-soft">
          <Link href="/goals" className="underline underline-offset-4">
            Pausing your goals
          </Link>{" "}
          for a while frees up {money(budget.saving_cents, { round: true })} a month. They will wait
          for you.
        </p>
      )}
    </Panel>
  );
}

function PayPanel({ profile, budget }: { profile: Schemas["ProfileRead"]; budget: BudgetData }) {
  const [editing, setEditing] = useState(false);
  if (editing || profile.monthly_income_cents === null) {
    return (
      <Panel title={editing ? "Change your pay" : "Add your pay to see what is left over"}>
        <ProfileForm
          // Whoever presses Add pay has some, so the between jobs box starts empty.
          profile={{ ...profile, monthly_income_cents: null }}
          parts={["pay"]}
          submitLabel={editing ? "Save pay" : "Show my budget"}
          onSaved={() => setEditing(false)}
        />
      </Panel>
    );
  }
  const change = (
    <Button look="quiet" className="px-0! font-normal!" onClick={() => setEditing(true)}>
      {profile.monthly_income_cents === 0 ? "Add pay" : "Change pay"}
    </Button>
  );
  if (profile.monthly_income_cents === 0) {
    return <MakingItLast profile={profile} budget={budget} aside={change} />;
  }
  return (
    <Panel title="How it adds up" aside={change}>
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
  const unsorted = budget.lines.find(({ category }) => category === "uncategorized");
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
            (budget.income_cents === 0
              ? " We trimmed the flexible ones to help your money last, but never by more than half."
              : " We trimmed the flexible ones to fit your pay, but never by more than half.")}
        </p>
      </PageHeader>
      <PayNote />
      <div className="stagger grid items-start gap-6 lg:grid-cols-[1fr_1.4fr]">
        <div className="space-y-6">
          <PayPanel profile={profileCall.data} budget={budget} />
          <LimitPanel lines={budget.lines} />
        </div>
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
            {budget.lines
              .filter(({ category }) => category !== "uncategorized")
              .toSorted((a, b) => Number(b.is_custom) - Number(a.is_custom))
              .map((line) => (
                <BudgetRow key={line.category} line={line} />
              ))}
            {unsorted && <UnsortedRow line={unsorted} />}
          </ul>
        </Panel>
      </div>
      <Disclaimer />
    </>
  );
}

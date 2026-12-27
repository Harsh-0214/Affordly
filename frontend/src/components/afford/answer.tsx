import Link from "next/link";
import type { Schemas } from "@/lib/api";
import { longDate, money, monthAndYear, plural } from "@/lib/format";
import { AiExplanation } from "../ai-explanation";
import { Explanation } from "../explanation";
import { VerdictSign } from "../verdict-sign";

type Answer = Schemas["AnswerRead"];

function Row({ label, cents, strong }: { label: string; cents: number; strong?: boolean }) {
  return (
    <div
      className={`flex justify-between gap-4 py-1.5 ${strong ? "border-t-2 border-ink font-bold" : ""}`}
    >
      <dt>{label}</dt>
      <dd className="figure shrink-0">{money(cents)}</dd>
    </div>
  );
}

function Working({ working }: { working: Schemas["Working"] }) {
  return (
    <details className="mt-6 border-t border-line pt-4">
      <summary className="min-h-11 content-center font-bold">How we worked this out</summary>
      <div className="mt-2 grid gap-x-10 gap-y-6 md:grid-cols-2">
        <section>
          <h3 className="mb-1 text-base">Free to spend now</h3>
          <dl>
            <Row label="Money in your bank" cents={working.cash_cents} />
            {working.card_debt_cents > 0 && (
              <Row label="Owed on cards" cents={-working.card_debt_cents} />
            )}
            {working.set_aside_cents > 0 && (
              <Row label="Put by for bigger bills to come" cents={-working.set_aside_cents} />
            )}
            <Row label="Safety cushion" cents={-working.cushion_cents} />
            <Row
              label={`Bills and everyday spending until ${longDate(working.through)}`}
              cents={-working.until_payday_cents}
            />
            <Row label="Free now" cents={working.spare_now_cents} strong />
          </dl>
        </section>
        <section>
          <h3 className="mb-1 text-base">Left over each month</h3>
          <dl>
            <Row
              label={working.next_payday ? "Average monthly pay" : "Regular pay, for now"}
              cents={working.income_cents}
            />
            <Row label="Usual spending" cents={-working.typical_spending_cents} />
            {working.scheduled_monthly_cents > 0 && (
              <Row label="Scheduled payments" cents={-working.scheduled_monthly_cents} />
            )}
            <Row label="Set aside for goals" cents={-working.goal_saving_cents} />
            <Row label="Left over" cents={working.monthly_free_cents} strong />
          </dl>
        </section>
      </div>
      <h3 className="mt-6 mb-1 text-base">What we assumed</h3>
      <ul className="list-disc space-y-1 pl-5 text-sm">
        <li>
          {working.cash_is_from_accounts
            ? "Your money is the total of the accounts you spend from, last checked"
            : "Your bank balance is what you typed in, after card debt,"}
          {working.cash_updated_on && ` on ${longDate(working.cash_updated_on)}`}. Money already
          saved for goals is separate.
        </li>
        {working.cushion_is_default && (
          <li>
            Your cushion is one usual month of essentials and unsorted spending, because you have
            not picked one.
          </li>
        )}
        <li>
          {working.next_payday
            ? "Your pay and spending stay about the same."
            : "You have no regular pay for now, so we look 30 days ahead and count on what you have."}{" "}
          {working.typical_months_used > 0
            ? `Usual spending is the average of your last ${plural(working.typical_months_used, "full month")}.`
            : "Usual spending is estimated from only a few weeks, so treat this as rough."}
        </li>
        <li>You pay the full price once, with no loan and no running costs.</li>
      </ul>
    </details>
  );
}

function GoalEffects({ answer }: { answer: Answer }) {
  const effects = answer.sooner?.effects ?? [];
  if (!answer.sooner) return null;
  return (
    <section className="mt-6 border-t border-line pt-5">
      <h3 className="text-base">If you paused your goals to buy it sooner</h3>
      <p className="mt-1">
        You could buy it around {longDate(answer.sooner.buy_date)}, but your goals would finish{" "}
        {plural(answer.sooner.months, "month")} later.
      </p>
      <ul className="mt-3 space-y-1">
        {effects.map((effect) => (
          <li key={effect.goal_id} className="flex flex-wrap justify-between gap-x-4">
            <span className="font-bold">{effect.name}</span>
            <span>
              {monthAndYear(effect.planned_date)} becomes {monthAndYear(effect.delayed_date)}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function AnswerPanel({ answer }: { answer: Answer }) {
  return (
    <section aria-label="Answer" className="animate-rise rounded-md bg-surface p-6 sm:p-10">
      <h2 className="text-xl break-words text-ink-soft">
        {answer.item}, <span className="figure">{money(answer.price_cents)}</span>
      </h2>
      <div className="mt-5 mb-6">
        <VerdictSign verdict={answer.verdict} />
      </div>
      <Explanation explanation={answer.explanation} />
      <AiExplanation
        key={`${answer.item} ${answer.price_cents}`}
        path="/affordability/explain"
        body={{ item: answer.item, price_cents: answer.price_cents }}
      />
      {answer.reason === "nothing_left_over" && (
        <p className="mt-3">
          <Link href="/budget" className="font-bold underline underline-offset-4">
            See where your budget could give
          </Link>
        </p>
      )}
      <GoalEffects answer={answer} />
      <Working working={answer.working} />
    </section>
  );
}

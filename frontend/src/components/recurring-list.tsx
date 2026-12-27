import type { Schemas } from "@/lib/api";
import { money, readable, shortDate } from "@/lib/format";

type Charge = Schemas["RecurringRead"];

export const RHYTHMS: Record<Schemas["Rhythm"], string> = {
  weekly: "every week",
  biweekly: "every two weeks",
  monthly: "every month",
  quarterly: "every three months",
  yearly: "every year",
};

export function RecurringList({ charges }: { charges: Charge[] }) {
  const active = charges.filter((charge) => charge.is_active);
  const stopped = charges.filter((charge) => !charge.is_active);
  if (charges.length === 0) {
    return (
      <p className="text-ink-soft">
        Nothing repeats yet. We need about three months of statements to spot a pattern.
      </p>
    );
  }
  return (
    <>
      <ul className="divide-y divide-line">
        {active.map((charge) => (
          <li key={charge.merchant} className="flex justify-between gap-4 py-3">
            <div className="min-w-0">
              <p className="break-words">{readable(charge.merchant)}</p>
              <p className="text-sm text-ink-soft">Next around {shortDate(charge.next_expected)}</p>
              {charge.increase_cents > 0 && (
                <p className="mt-1 inline-block rounded-sm bg-tint px-2.5 py-0.5 text-sm">
                  Went up by {money(charge.increase_cents)}
                </p>
              )}
            </div>
            <div className="shrink-0 text-right">
              <p className="figure font-bold">{money(charge.latest_cents)}</p>
              <p className="text-sm text-ink-soft">{RHYTHMS[charge.rhythm]}</p>
            </div>
          </li>
        ))}
      </ul>
      {stopped.length > 0 && (
        <p className="mt-3 text-sm text-ink-soft">
          Looks stopped: {stopped.map((charge) => readable(charge.merchant)).join(", ")}.
        </p>
      )}
    </>
  );
}

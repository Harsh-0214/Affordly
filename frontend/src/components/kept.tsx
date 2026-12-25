import type { Schemas } from "@/lib/api";
import { money, monthName } from "@/lib/format";
import { ProgressBar } from "./ui/progress";

/** Newest month first: how much of the money that came in was still there at the end. */
export function Kept({ history }: { history: Schemas["MonthTotalsRead"][] }) {
  return (
    <ul className="divide-y divide-line">
      {history.toReversed().map((month) => {
        const over = month.kept_cents < 0;
        const used = month.in_cents > 0 ? (month.out_cents / month.in_cents) * 100 : 100;
        return (
          <li key={month.month} className="py-3 first:pt-0">
            <div className="mb-1.5 flex items-baseline justify-between gap-4">
              <h3 className="text-base">
                {monthName(month.month)}
                {month.is_partial && <span className="font-normal text-ink-soft"> so far</span>}
              </h3>
              <p className={`figure font-bold ${over ? "text-stop" : "text-go"}`}>
                {money(Math.abs(month.kept_cents), { round: true })} {over ? "overspent" : "kept"}
              </p>
            </div>
            <ProgressBar
              percent={Math.min(Math.max(used, 0), 100)}
              tone={over ? "bg-stop" : undefined}
            />
            <p className="mt-1.5 text-sm text-ink-soft">
              Spent {money(month.out_cents, { round: true })} of the{" "}
              {money(month.in_cents, { round: true })} that came in
            </p>
          </li>
        );
      })}
    </ul>
  );
}

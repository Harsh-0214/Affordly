import { useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { nearDate } from "@/lib/format";
import { Button } from "../ui/button";
import { Confirm } from "../ui/confirm";
import { balanceWords } from "./words";

/** The balances behind the chart, so one that was mistyped can be taken out. */
export function KnownBalances({ account }: { account: Schemas["AccountDetailRead"] }) {
  const [removing, setRemoving] = useState<string>();
  const { known } = account.history;
  if (known.length < 2) return null;
  return (
    <details className="mt-6 border-t border-line pt-3">
      <summary className="min-h-11 font-semibold">The balances behind this</summary>
      <ul className="divide-y divide-line">
        {known.toReversed().map(({ day, cents }) => (
          <li key={day} className="py-2">
            <div className="flex min-h-11 flex-wrap items-center justify-between gap-x-4">
              <p>
                <strong className="figure">{balanceWords(cents, account.is_owed)}</strong>{" "}
                <span className="text-ink-soft">on {nearDate(day)}</span>
              </p>
              {day === account.balance_updated_on ? (
                <span className="text-sm text-ink-soft">Your balance now</span>
              ) : (
                removing !== day && (
                  <Button
                    look="quiet"
                    className="px-0! font-normal!"
                    aria-label={`That one's not right, ${nearDate(day)}`}
                    onClick={() => setRemoving(day)}
                  >
                    That one&apos;s not right
                  </Button>
                )
              )}
            </div>
            {removing === day && (
              <div className="py-2">
                <Confirm
                  title={`Remove the balance from ${nearDate(day)}`}
                  confirmLabel="Remove it"
                  action={() => api(`/accounts/${account.id}/balances/${day}`, "DELETE")}
                  close={() => setRemoving(undefined)}
                >
                  No worries, it happens. We&apos;ll take it out and redraw the chart without it.
                </Confirm>
              </div>
            )}
          </li>
        ))}
      </ul>
    </details>
  );
}

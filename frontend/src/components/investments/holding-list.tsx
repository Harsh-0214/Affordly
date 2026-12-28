import type { Schemas } from "@/lib/api";
import { money } from "@/lib/format";
import type { DayMove } from "@/lib/portfolio/day";

type Holding = Schemas["HoldingRead"];

const shares = new Intl.NumberFormat("en-CA", { maximumFractionDigits: 4 });
export const isKnown = <T extends Holding>(holding: T): holding is T & { cost_cents: number } =>
  holding.cost_cents !== null;

export function Change({ value, cost }: { value: number; cost: number }) {
  const change = value - cost;
  const percent = cost > 0 ? ` (${Math.abs(Math.round((change / cost) * 1000) / 10)}%)` : "";
  return (
    <span className={`figure ${change < 0 ? "text-stop" : "text-go"}`}>
      {change < 0 ? "Down" : "Up"} {money(Math.abs(change), { round: true })}
      {percent}
    </span>
  );
}

export function Day({ move }: { move: DayMove }) {
  if (move.cents === 0) return <>No change {move.when}</>;
  return (
    <>
      <Change value={move.before_cents + move.cents} cost={move.before_cents} /> {move.when}
    </>
  );
}

export function HoldingList({ holdings }: { holdings: Holding[] }) {
  return (
    <ul className="divide-y divide-line">
      {holdings.map((holding) => (
        <li key={holding.symbol} className="flex justify-between gap-4 py-3">
          <div className="min-w-0">
            <p>
              <strong>{holding.symbol}</strong>{" "}
              {holding.name.toUpperCase() !== holding.symbol && (
                <span className="break-words text-ink-soft">{holding.name}</span>
              )}
            </p>
            {holding.quantity !== null && (
              <p className="figure text-sm text-ink-soft">
                {shares.format(holding.quantity)} {holding.quantity === 1 ? "share" : "shares"} at{" "}
                {money(Math.round(holding.value_cents / holding.quantity))}
              </p>
            )}
          </div>
          <div className="shrink-0 text-right">
            <p className="figure font-bold">{money(holding.value_cents)}</p>
            {isKnown(holding) && holding.cost_cents !== holding.value_cents && (
              <p className="text-sm">
                <Change value={holding.value_cents} cost={holding.cost_cents} />
              </p>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}

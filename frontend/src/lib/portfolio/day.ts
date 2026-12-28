import type { Schemas } from "../api";
import { today, weekday } from "../format";

type Holding = Pick<Schemas["HoldingRead"], "value_cents" | "day_change_cents" | "day_change_on">;

export type DayMove = { cents: number; before_cents: number; when: string };

/** How the last trading day went, for everything we follow. A coin also trades on a Sunday, so
 * this is about the day that most of the money last moved on. */
export function lastDay(holdings: Holding[], now = today()): DayMove | undefined {
  const byDay = new Map<string, { worth: number; change: number }>();
  for (const { value_cents, day_change_cents: change, day_change_on: day } of holdings) {
    if (change === null || day === null) continue;
    const sum = byDay.get(day) ?? { worth: 0, change: 0 };
    byDay.set(day, { worth: sum.worth + value_cents, change: sum.change + change });
  }
  const [main] = [...byDay].toSorted(([, a], [, b]) => b.worth - a.worth);
  if (!main) return undefined;
  const [day, { worth, change }] = main;
  return {
    cents: change,
    before_cents: worth - change,
    when: day === now ? "today" : `on ${weekday(day)}`,
  };
}

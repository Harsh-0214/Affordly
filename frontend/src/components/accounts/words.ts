import type { GroupId } from "@/lib/accounts";
import type { Schemas } from "@/lib/api";
import { money, monthAndYear, monthName, nearDate, plural, today } from "@/lib/format";
import { dayNumber } from "./scale";

/** Older than this, a change is history and not how the account is doing now. */
const RECENT_DAYS = 14;

/** A card that was paid too much is in credit. "Minus $50 owed" would only puzzle people. */
export function balanceWords(cents: number, owed: boolean): string {
  if (!owed) return money(cents);
  return cents < 0 ? `${money(-cents)} in credit` : `${money(cents)} owed`;
}

/** Which way it went. Owing less is the good direction for a card or a loan. */
export function trendWords(progress: Schemas["ProgressRead"], owed: boolean, now = today()) {
  const change = progress.change_cents;
  const from = progress.points[0]!.day;
  const to = progress.points.at(-1)!.day;
  const isOld = dayNumber(now) - dayNumber(to) > RECENT_DAYS;
  const dates = isOld
    ? `from ${nearDate(from, now)} to ${nearDate(to, now)}`
    : `since ${nearDate(from, now)}`;
  if (change === 0) return { way: "No change", size: "", rest: dates, good: false };
  const good = change < 0 === owed;
  return {
    way: change < 0 ? "Down" : "Up",
    size: money(Math.abs(change), { round: Math.abs(change) >= 100 }),
    rest: `${dates}${good && owed && !isOld ? ", nice work" : ""}`,
    good,
  };
}

function oneMonth(month: string, now: string): string {
  if (month === now.slice(0, 7)) return "This month";
  return `In ${month.slice(0, 4) === now.slice(0, 4) ? monthName(month) : monthAndYear(month)}`;
}

/** What all the months add up to, with something kind or useful to say about it. */
export function monthSummary(
  id: GroupId,
  months: Schemas["MonthFlowRead"][],
  now = today(),
): string {
  const extra = months.reduce((sum, month) => sum + month.in_cents - month.out_cents, 0);
  const size = money(Math.abs(extra), { round: true });
  const over =
    months.length === 1
      ? oneMonth(months[0]!.month, now)
      : `Over ${plural(months.length, "month")}`;
  if (Math.abs(extra) < 5_000) return `${over}, it came out just about even.`;
  if (id === "owed") {
    return extra > 0
      ? `${over}, you paid off ${size} more than you added. Nice work.`
      : `${over}, you added ${size} more than you paid off. Even a little extra on each payment turns that around.`;
  }
  if (id === "savings") {
    return extra > 0
      ? `${over}, you put in ${size} more than you took out. Future you says thanks.`
      : `${over}, you took out ${size} more than you put in. That's what savings are for, and a bit each payday builds it back.`;
  }
  return extra > 0
    ? `${over}, ${size} more came in than went out. Some of it could move to savings while you're ahead.`
    : `${over}, ${size} more went out than came in. Money moved to savings counts too, so it may be good news.`;
}

import { monthAndYear } from "@/lib/format";
import { ALL } from "@/lib/period";
import { Icon } from "./ui/icon";

const STEP =
  "flex size-11 items-center justify-center text-ink-soft transition-colors hover:text-ink disabled:opacity-35 disabled:cursor-not-allowed";

/** One step back, one step forward, any month, or everything. The same on every page. */
export function PeriodBar({
  months,
  value,
  onPick,
}: {
  /** Oldest first. */
  months: string[];
  value: string;
  onPick: (period: string) => void;
}) {
  const newest = months.at(-1);
  if (!newest) return null;
  const everything = value === ALL;
  const place = months.indexOf(value);
  // From everything, one step back is the newest month.
  const before = everything ? newest : months[place - 1];
  const after = everything || place < 0 ? undefined : months[place + 1];
  return (
    <div role="group" aria-label="Period" className="flex flex-wrap items-center gap-2">
      <div
        className={`flex items-center rounded-sm border bg-surface ${everything ? "border-line" : "border-line-strong"}`}
      >
        <button
          type="button"
          aria-label="Earlier month"
          disabled={!before}
          onClick={() => before && onPick(before)}
          className={STEP}
        >
          <Icon name="left" />
        </button>
        <select
          aria-label="Month"
          value={everything ? "" : value}
          onChange={(event) => onPick(event.target.value)}
          className="min-h-11 appearance-none bg-transparent sm:px-1 text-center font-semibold [text-align-last:center]"
        >
          {everything && <option value="">Pick a month</option>}
          {months.toReversed().map((month) => (
            <option key={month} value={month}>
              {monthAndYear(month)}
            </option>
          ))}
        </select>
        <button
          type="button"
          aria-label="Later month"
          disabled={!after}
          onClick={() => after && onPick(after)}
          className={STEP}
        >
          <Icon name="right" />
        </button>
      </div>
      <button
        type="button"
        aria-pressed={everything}
        onClick={() => onPick(everything ? newest : ALL)}
        className={`min-h-11 rounded-sm border px-3 sm:px-4 font-semibold transition-colors ${
          everything
            ? "border-action bg-action text-on-action"
            : "border-line-strong bg-surface hover:bg-tint"
        }`}
      >
        Everything
      </button>
    </div>
  );
}

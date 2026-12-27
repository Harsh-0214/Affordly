import type { Schemas } from "@/lib/api";
import { money, monthShort } from "@/lib/format";
import { ALL } from "@/lib/period";

const SHOWN = 12;

/** Every month as a bar, as tall as what was spent. Press one to open it. */
export function MonthStrip({
  grid,
  value,
  onPick,
}: {
  grid: Schemas["MonthGridRead"];
  value: string;
  onPick: (month: string) => void;
}) {
  const place = grid.months.indexOf(value);
  const end = place < 0 ? grid.months.length : Math.max(place + 1, SHOWN);
  const months = grid.months.slice(Math.max(0, end - SHOWN), end);
  const top = Math.max(1, ...grid.out_cents);
  return (
    <div role="group" aria-label="Spending in each month" className="flex h-40 gap-1 sm:gap-2">
      {months.map((month, index) => {
        const cents = grid.out_cents[grid.months.indexOf(month)] ?? 0;
        const current = month === value;
        const lit = current || value === ALL;
        return (
          <button
            key={month}
            type="button"
            aria-pressed={current}
            onClick={() => onPick(month)}
            className="group flex min-w-6 max-w-24 flex-1 flex-col justify-end gap-1.5 rounded-sm"
          >
            <span
              className={`text-center text-sm font-semibold max-sm:sr-only ${
                current
                  ? ""
                  : "opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100"
              }`}
            >
              {money(cents, { round: true })}
            </span>
            <span className="flex min-h-0 grow items-end">
              <span
                className={`block min-h-1.5 w-full origin-bottom animate-lift rounded-[8px] transition-colors duration-200 ${
                  lit ? "bg-on-slab" : "bg-on-slab/25 group-hover:bg-on-slab/45"
                }`}
                style={{
                  height: `${(Math.max(cents, 0) / top) * 100}%`,
                  animationDelay: `${index * 30}ms`,
                }}
              />
            </span>
            <span className={`text-xs sm:text-sm ${current ? "font-bold" : "text-on-slab-soft"}`}>
              {monthShort(month)}
              <span className="sr-only"> {month.slice(0, 4)}</span>
            </span>
          </button>
        );
      })}
    </div>
  );
}

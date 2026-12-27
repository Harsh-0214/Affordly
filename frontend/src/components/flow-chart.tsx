"use client";

import { useState } from "react";
import type { Schemas } from "@/lib/api";
import { money, monthAndYear, monthShort } from "@/lib/format";

/** Money in beside money out, a pair of bars for each month. Press a month to open it. */
export function FlowChart({
  grid,
  onPick,
}: {
  grid: Schemas["MonthGridRead"];
  onPick: (month: string) => void;
}) {
  const [hovered, setHovered] = useState<number>();
  const { months, in_cents: came, out_cents: went } = grid;
  const top = Math.max(1, ...came, ...went);
  const index = hovered ?? months.length - 1;
  const height = (cents: number) => `${(Math.max(cents, 0) / top) * 100}%`;
  return (
    <figure>
      <figcaption className="mb-4 flex flex-wrap items-baseline gap-x-6 gap-y-1 text-sm">
        <strong className="min-w-32 text-base">{monthAndYear(months[index]!)}</strong>
        <span className="flex items-baseline gap-2">
          <span aria-hidden className="size-2.5 rounded-[2px] bg-go" />
          Money in <strong className="figure">{money(came[index]!, { round: true })}</strong>
        </span>
        <span className="flex items-baseline gap-2">
          <span aria-hidden className="size-2.5 rounded-[2px] bg-accent" />
          Money out <strong className="figure">{money(went[index]!, { round: true })}</strong>
        </span>
      </figcaption>
      <div
        role="group"
        aria-label="Money in and out by month"
        onPointerLeave={() => setHovered(undefined)}
        className="flex h-64 overflow-x-auto sm:h-96"
      >
        {months.map((month, place) => (
          <button
            key={month}
            type="button"
            aria-label={`${monthShort(month)} ${month.slice(0, 4)}: ${money(came[place]!)} in, ${money(went[place]!)} out. Open this month.`}
            onPointerEnter={() => setHovered(place)}
            onFocus={() => setHovered(place)}
            onClick={() => onPick(month)}
            className="flex min-w-9 flex-1 flex-col gap-1.5 rounded-t-sm pt-1 -outline-offset-3 transition-colors hover:bg-tint"
          >
            <span className="flex w-full grow items-end justify-center gap-0.5 border-b border-line-strong">
              <span
                className="w-full max-w-5 rounded-t-[4px] bg-go"
                style={{ height: height(came[place]!) }}
              />
              <span
                className="w-full max-w-5 rounded-t-[4px] bg-accent"
                style={{ height: height(went[place]!) }}
              />
            </span>
            <span className={`text-xs ${place === index ? "font-semibold" : "text-ink-soft"}`}>
              {monthShort(month)}
            </span>
          </button>
        ))}
      </div>
    </figure>
  );
}

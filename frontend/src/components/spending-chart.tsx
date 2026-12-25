"use client";

import { type PointerEvent, useState } from "react";
import type { Schemas } from "@/lib/api";
import { daysInMonth, money, monthName } from "@/lib/format";

function line(totals: number[], days: number, top: number): string {
  return totals
    .map((cents, index) => {
      const x = (index / (days - 1)) * 100;
      const y = 100 - (Math.max(cents, 0) / top) * 100;
      return `${index ? "L" : "M"}${x.toFixed(2)} ${y.toFixed(2)}`;
    })
    .join("");
}

/** Spending as it built up, day by day. Slide a finger, the pointer or the arrow keys along it. */
export function SpendingChart({
  comparison,
  before,
}: {
  comparison: Schemas["ComparisonRead"];
  before: string;
}) {
  const current = comparison.current_running_cents;
  const previous = comparison.previous_running_cents;
  const [picked, setPicked] = useState<number>();
  if (current.length < 2) return null;

  const month = monthName(comparison.month);
  const days = Math.max(daysInMonth(comparison.month), previous.length);
  const top = Math.max(1, ...current, ...previous) * 1.05;
  const index = Math.min(picked ?? current.length - 1, current.length - 1);
  const cents = current[index] ?? 0;
  const earlier = previous.length ? previous[Math.min(index, previous.length - 1)] : undefined;
  const left = `${(index / (days - 1)) * 100}%`;
  const y = `${100 - (Math.max(cents, 0) / top) * 100}%`;
  const drawn = line(current, days, top);
  const edge = ((current.length - 1) / (days - 1)) * 100;

  function follow(event: PointerEvent<HTMLDivElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const share = (event.clientX - box.left) / box.width;
    setPicked(Math.min(Math.max(Math.round(share * (days - 1)), 0), current.length - 1));
  }

  return (
    <figure className="mb-10 animate-fade [animation-delay:150ms]">
      <figcaption className="mb-4 flex flex-wrap items-center gap-x-6 gap-y-1 text-sm">
        <span className="flex items-center gap-2">
          <span aria-hidden className="h-1 w-4 rounded-full bg-accent" />
          {month} {index + 1}
          <strong className="figure text-base">{money(cents)}</strong>
        </span>
        {earlier !== undefined && (
          <span className="flex items-center gap-2 text-ink-soft">
            <span aria-hidden className="h-1 w-4 rounded-full bg-line-strong" />
            {before} {Math.min(index + 1, previous.length)}
            <strong className="figure text-base">{money(earlier)}</strong>
          </span>
        )}
      </figcaption>
      <div
        className="relative h-52 cursor-crosshair touch-pan-y rounded-sm has-focus-visible:outline-3 has-focus-visible:outline-offset-8 has-focus-visible:outline-accent sm:h-72"
        onPointerDown={follow}
        onPointerMove={follow}
        onPointerLeave={() => setPicked(undefined)}
      >
        <svg
          aria-hidden
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          className="absolute inset-0 size-full overflow-visible"
        >
          <defs>
            <linearGradient id="spending-fill" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0" stopColor="var(--color-accent)" stopOpacity="0.2" />
              <stop offset="1" stopColor="var(--color-accent)" stopOpacity="0" />
            </linearGradient>
          </defs>
          <g fill="none" strokeLinejoin="round" strokeLinecap="round" className="animate-reveal">
            {previous.length > 0 && (
              <path
                d={line(previous, days, top)}
                stroke="var(--color-line-strong)"
                strokeWidth="1.5"
                strokeDasharray="1 5"
                vectorEffect="non-scaling-stroke"
              />
            )}
            <path d={`${drawn}L${edge} 100L0 100Z`} fill="url(#spending-fill)" />
            <path
              d={drawn}
              stroke="var(--color-accent)"
              strokeWidth="3"
              vectorEffect="non-scaling-stroke"
            />
          </g>
        </svg>
        {picked !== undefined && (
          <span aria-hidden className="absolute inset-y-0 w-px bg-line-strong" style={{ left }} />
        )}
        <span
          aria-hidden
          className="absolute size-4 -translate-1/2 animate-pop rounded-full border-3 border-surface bg-accent shadow-[0_2px_8px_rgb(10_28_48/0.3)] [animation-delay:900ms]"
          style={{ left, top: y }}
        />
        <input
          type="range"
          aria-label={`Spending by day in ${month}`}
          aria-valuetext={`${month} ${index + 1}: ${money(cents)} spent so far${
            earlier === undefined ? "" : `, compared with ${money(earlier)} in ${before}`
          }`}
          min={1}
          max={current.length}
          value={index + 1}
          onChange={(event) => setPicked(Number(event.target.value) - 1)}
          onBlur={() => setPicked(undefined)}
          className="pointer-events-none absolute inset-0 size-full opacity-0"
        />
      </div>
      <div aria-hidden className="mt-4 flex justify-between text-sm text-ink-soft">
        <span>{month} 1</span>
        <span>Day {days}</span>
      </div>
    </figure>
  );
}

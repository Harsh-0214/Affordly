"use client";

import { type PointerEvent, useId, useState } from "react";
import type { Schemas } from "@/lib/api";
import { money, nearDate } from "@/lib/format";
import { dayNumber, ticks } from "./scale";
import { balanceWords } from "./words";

type Point = Schemas["PointRead"];

/**
 * The balance over time. The line is worked out from statements, one piece for each stretch we
 * have, and the rings are balances we were given. Slide a finger, the pointer or the arrow keys.
 */
export function BalanceChart({
  history,
  owed = false,
  what = owed ? "What you owed, day by day" : "Balance, day by day",
}: {
  history: Pick<Schemas["HistoryRead"], "known" | "lines">;
  owed?: boolean;
  /** Said to anyone who moves along the line without seeing it. */
  what?: string;
}) {
  const [picked, setPicked] = useState<number>();
  const fill = useId();
  const { known, lines } = history;
  const given = new Set(known.map(({ day }) => day));
  const drawn = new Set(lines.flat().map(({ day }) => day));
  const stops = [...lines.flat(), ...known.filter(({ day }) => !drawn.has(day))].toSorted((a, b) =>
    a.day.localeCompare(b.day),
  );
  if (stops.length < 2) return null;

  const marks = ticks(stops.map(({ cents }) => cents));
  const low = marks[0]!;
  const high = marks.at(-1)!;
  const start = dayNumber(stops[0]!.day);
  const span = dayNumber(stops.at(-1)!.day) - start;
  const x = ({ day }: Point) => ((dayNumber(day) - start) / span) * 100;
  const y = (cents: number) => 100 - ((cents - low) / (high - low)) * 100;
  const path = (line: Point[]) =>
    line
      .map((point, index) => {
        return `${index ? "L" : "M"}${x(point).toFixed(3)} ${y(point.cents).toFixed(3)}`;
      })
      .join("");
  const index = Math.min(picked ?? stops.length - 1, stops.length - 1);
  const stop = stops[index]!;
  const says = balanceWords(stop.cents, owed);
  const origin = given.has(stop.day)
    ? ", a balance you gave us"
    : known.length > 0
      ? ", worked out from your statements"
      : "";

  function follow(event: PointerEvent<HTMLDivElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const share = ((event.clientX - box.left) / box.width) * 100;
    let nearest = 0;
    stops.forEach((point, place) => {
      if (Math.abs(x(point) - share) < Math.abs(x(stops[nearest]!) - share)) nearest = place;
    });
    setPicked(nearest);
  }

  return (
    <figure className="animate-fade [animation-delay:150ms]">
      <figcaption className="mb-5">
        <p>
          <strong className="figure text-2xl">{says}</strong>{" "}
          <span className="text-ink-soft">on {nearDate(stop.day)}</span>
        </p>
        <ul className="mt-1 flex flex-wrap gap-x-6 gap-y-1 text-sm text-ink-soft empty:hidden">
          {known.length > 0 && lines.length > 0 && (
            <li className="flex items-center gap-2">
              <span aria-hidden className="h-1 w-4 rounded-full bg-chart" />
              Worked out from your statements
            </li>
          )}
          {known.length > 0 && (
            <li className="flex items-center gap-2">
              <span aria-hidden className="size-3 rounded-full border-3 border-chart bg-surface" />
              {known.length === 1 ? "The balance you gave us" : "Balances you gave us"}
            </li>
          )}
        </ul>
      </figcaption>
      <div className="flex gap-3">
        <div aria-hidden className="relative w-14 shrink-0 text-right text-sm text-ink-soft">
          {marks.map((mark) => (
            <span
              key={mark}
              className="figure absolute right-0 -translate-y-1/2"
              style={{ top: `${y(mark)}%` }}
            >
              {money(mark, { round: true })}
            </span>
          ))}
        </div>
        <div
          className="relative mr-2 h-52 grow cursor-crosshair touch-pan-y rounded-sm has-focus-visible:outline-3 has-focus-visible:outline-offset-8 has-focus-visible:outline-accent sm:h-80"
          onPointerDown={follow}
          onPointerMove={follow}
          onPointerLeave={() => setPicked(undefined)}
        >
          {marks.map((mark) => (
            <span
              key={mark}
              aria-hidden
              className={`absolute inset-x-0 h-px ${mark === 0 ? "bg-line-strong" : "bg-line"}`}
              style={{ top: `${y(mark)}%` }}
            />
          ))}
          <svg
            aria-hidden
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
            className="absolute inset-0 size-full overflow-visible"
          >
            <defs>
              <linearGradient id={fill} x1="0" x2="0" y1="0" y2="1">
                <stop offset="0" stopColor="var(--color-chart)" stopOpacity="0.24" />
                <stop offset="1" stopColor="var(--color-chart)" stopOpacity="0" />
              </linearGradient>
            </defs>
            <g fill="none" strokeLinejoin="round" strokeLinecap="round" className="animate-reveal">
              {lines.map((line) => (
                <g key={line[0]!.day}>
                  {low === 0 && (
                    <path
                      d={`${path(line)}L${x(line.at(-1)!)} 100L${x(line[0]!)} 100Z`}
                      fill={`url(#${fill})`}
                    />
                  )}
                  <path
                    d={path(line)}
                    stroke="var(--color-chart)"
                    strokeWidth="3"
                    vectorEffect="non-scaling-stroke"
                  />
                </g>
              ))}
            </g>
          </svg>
          {picked !== undefined && (
            <span
              aria-hidden
              className="absolute inset-y-0 w-px bg-line-strong"
              style={{ left: `${x(stop)}%` }}
            />
          )}
          {known.map((point) => (
            <span
              key={point.day}
              aria-hidden
              className="absolute size-3.5 -translate-1/2 rounded-full border-3 border-chart bg-surface"
              style={{ left: `${x(point)}%`, top: `${y(point.cents)}%` }}
            />
          ))}
          {picked !== undefined && (
            <span
              aria-hidden
              className="absolute size-4 -translate-1/2 rounded-full border-3 border-surface bg-chart shadow-[0_2px_8px_rgb(0_0_0/0.3)]"
              style={{ left: `${x(stop)}%`, top: `${y(stop.cents)}%` }}
            />
          )}
          <input
            type="range"
            aria-label={what}
            aria-valuetext={`${nearDate(stop.day)}: ${says}${origin}`}
            min={0}
            max={stops.length - 1}
            value={index}
            onChange={(event) => setPicked(Number(event.target.value))}
            onBlur={() => setPicked(undefined)}
            className="pointer-events-none absolute inset-0 size-full opacity-0"
          />
        </div>
      </div>
      <div aria-hidden className="mt-4 mr-2 ml-17 flex justify-between text-sm text-ink-soft">
        <span>{nearDate(stops[0]!.day)}</span>
        <span>{nearDate(stops.at(-1)!.day)}</span>
      </div>
    </figure>
  );
}

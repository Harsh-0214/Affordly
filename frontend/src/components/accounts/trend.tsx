import type { Schemas } from "@/lib/api";
import { money, nearDate } from "@/lib/format";
import { dayNumber } from "./scale";

type Progress = Schemas["ProgressRead"];

const WIDTH = 96;
const HEIGHT = 32;
const EDGE = 4;

/** A tiny picture of the balance. Dots alone mean we only know those days. */
function Sparkline({ progress }: { progress: Progress }) {
  const values = progress.points.map(({ cents }) => cents);
  const days = progress.points.map(({ day }) => dayNumber(day));
  const low = Math.min(...values);
  const size = Math.max(...values) - low;
  const first = days[0]!;
  const span = days.at(-1)! - first;
  const places = values.map((cents, index) => ({
    x: EDGE + ((days[index]! - first) / span) * (WIDTH - 2 * EDGE),
    y: size === 0 ? HEIGHT / 2 : HEIGHT - EDGE - ((cents - low) / size) * (HEIGHT - 2 * EDGE),
  }));
  const dots = progress.is_line ? places.slice(-1) : places;
  return (
    <svg
      aria-hidden
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      className="h-8 w-24 shrink-0 animate-reveal overflow-visible"
    >
      {progress.is_line && (
        <polyline
          points={places.map(({ x, y }) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ")}
          fill="none"
          stroke="var(--color-chart)"
          strokeWidth="2.5"
          strokeLinejoin="round"
          strokeLinecap="round"
        />
      )}
      {dots.map(({ x, y }) => (
        <circle key={x} cx={x} cy={y} r="3.5" fill="var(--color-chart)" />
      ))}
    </svg>
  );
}

/** Which way it went, in words. Owing less is the good direction for a card or a loan. */
export function TrendText({ progress, owed }: { progress: Progress; owed: boolean }) {
  const change = progress.change_cents;
  const since = `since ${nearDate(progress.points[0]!.day)}`;
  if (change === 0) return <span>Same as on {nearDate(progress.points[0]!.day)}</span>;
  const size = money(Math.abs(change), { round: Math.abs(change) >= 100 });
  return (
    <span className={change < 0 === owed ? "text-go" : ""}>
      {change < 0 ? "Down" : "Up"} <strong className="figure">{size}</strong> {since}
      {change < 0 && owed && ", nice work"}
    </span>
  );
}

export function Trend({ progress, owed }: { progress: Progress; owed: boolean }) {
  return (
    <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
      <Sparkline progress={progress} />
      <p>
        <TrendText progress={progress} owed={owed} />
      </p>
    </div>
  );
}

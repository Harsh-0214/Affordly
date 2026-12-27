/** The biggest part gets the strongest colour, in the bar and in the tile beside its name. */
const SHADES = [
  "bg-share-1 text-on-share-big",
  "bg-share-2 text-on-share-big",
  "bg-share-3 text-on-share-big",
  "bg-share-4 text-on-slab",
  "bg-share-5 text-on-share-small",
  "bg-share-6 text-on-share-small",
];
const REST = "bg-well text-ink-soft";

export const shade = (place: number) => SHADES[place] ?? REST;

/** One bar cut into parts. Decoration only: every part is written out under it. */
export function ShareBar({ values }: { values: number[] }) {
  const total = values.reduce((sum, value) => sum + value, 0);
  const rest = values.slice(SHADES.length).reduce((sum, value) => sum + value, 0);
  const parts = [...values.slice(0, SHADES.length), rest].filter((value) => value > 0);
  return (
    <div aria-hidden className="mb-4 flex h-9 animate-reveal gap-0.5 overflow-hidden rounded-sm">
      {parts.map((value, place) => (
        <span
          key={place}
          className={`min-w-1 ${shade(place)}`}
          style={{ width: `${(value / total) * 100}%` }}
        />
      ))}
    </div>
  );
}

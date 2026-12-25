/** Decoration only: the same numbers are always written out beside it. */
export function ProgressBar({
  percent,
  thick = false,
  tone = "bg-accent",
}: {
  percent: number;
  thick?: boolean;
  tone?: string;
}) {
  return (
    <div aria-hidden className={`overflow-hidden rounded-full bg-mint ${thick ? "h-3.5" : "h-2"}`}>
      <div
        className={`h-full animate-grow rounded-full transition-[width] duration-700 ease-glide ${tone}`}
        style={{ width: `${percent}%` }}
      />
    </div>
  );
}

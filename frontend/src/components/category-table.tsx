import type { Schemas } from "@/lib/api";
import { CATEGORY_LABELS } from "@/lib/categories";
import { money } from "@/lib/format";

type Comparison = Schemas["ComparisonRead"];

function changeText(row: Schemas["CategoryChangeRead"]): string {
  if (row.previous_cents <= 0) return "New";
  if (Math.abs(row.change_cents) < 100) return "Same";
  const direction = row.change_cents > 0 ? "more" : "less";
  return `${money(Math.abs(row.change_cents), { round: true })} ${direction}`;
}

/** A table first, so every number is readable as text. The bars only add a quick visual. */
export function CategoryTable({ comparison, before }: { comparison: Comparison; before: string }) {
  const rows = comparison.categories.filter(
    (row) => row.current_cents > 0 || row.previous_cents > 0,
  );
  const longest = Math.max(1, ...rows.flatMap((r) => [r.current_cents, r.previous_cents]));
  const width = (cents: number) => `${(Math.max(cents, 0) / longest) * 100}%`;

  return (
    <table className="w-full border-collapse">
      <caption className="sr-only">Spending by category compared with {before}</caption>
      <thead className="text-left text-sm text-ink-soft">
        <tr>
          <th scope="col" className="pb-2 font-normal">
            Category
          </th>
          <th scope="col" className="pb-2 text-right font-normal">
            Spent
          </th>
          {comparison.has_previous && (
            <th scope="col" className="w-28 pb-2 text-right font-normal sm:w-32">
              Change
            </th>
          )}
        </tr>
      </thead>
      {rows.map((row) => (
        <tbody key={row.category} className="border-t border-line">
          <tr>
            <th scope="row" className="pt-3 text-left font-normal">
              {CATEGORY_LABELS[row.category]}
            </th>
            <td className="figure pt-3 text-right font-bold">{money(row.current_cents)}</td>
            {comparison.has_previous && (
              <td className="pt-3 text-right text-sm text-ink-soft">{changeText(row)}</td>
            )}
          </tr>
          <tr aria-hidden>
            <td colSpan={comparison.has_previous ? 3 : 2} className="pt-1.5 pb-3">
              <div className="relative h-2 rounded-full bg-canvas">
                <div
                  className="absolute inset-y-0 left-0 animate-grow rounded-full bg-accent transition-[width] duration-700 ease-glide"
                  style={{ width: width(row.current_cents) }}
                />
                {comparison.has_previous && row.previous_cents > 0 && (
                  <div
                    className="absolute -inset-y-1 w-0.5 rounded-full bg-night"
                    style={{ left: `calc(${width(row.previous_cents)} - 1px)` }}
                  />
                )}
              </div>
            </td>
          </tr>
        </tbody>
      ))}
    </table>
  );
}

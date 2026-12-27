import Link from "next/link";
import { useState } from "react";
import type { Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money } from "@/lib/format";
import { Button } from "./ui/button";
import { CategoryIcon } from "./ui/icon";
import { shade, ShareBar } from "./ui/shares";

type Row = Schemas["CategoryChangeRead"];

const SHOWN_FIRST = 6;
const NOTICEABLE_CENTS = 2_000;

/** Said in words, and only when it is big enough to matter. */
function change(row: Row, before: string): string | undefined {
  const size = Math.abs(row.change_cents);
  if (size < NOTICEABLE_CENTS || size * 4 < row.previous_cents) return undefined;
  if (row.previous_cents <= 0) return `Nothing in ${before}`;
  return `${money(size, { round: true })} ${row.change_cents > 0 ? "more" : "less"} than ${before}`;
}

/** Biggest first. The bar is the whole month, cut into the categories listed under it. */
export function WhereItWent({
  comparison,
  before,
}: {
  comparison: Schemas["ComparisonRead"];
  before: string;
}) {
  const { label } = useCategories();
  const [showAll, setShowAll] = useState(false);
  const rows = comparison.categories.filter((row) => row.current_cents > 0);
  const total = rows.reduce((sum, row) => sum + row.current_cents, 0);
  const shown = showAll ? rows : rows.slice(0, SHOWN_FIRST);
  if (rows.length === 0) return <p className="text-ink-soft">Nothing spent yet.</p>;

  return (
    <>
      <ShareBar values={rows.map((row) => row.current_cents)} />
      <ul>
        {shown.map((row, place) => {
          const share = (row.current_cents / total) * 100;
          const note = comparison.has_previous && change(row, before);
          return (
            <li key={row.category} className="flex items-center gap-4 py-2">
              <CategoryIcon category={row.category} className={shade(place)} />
              <div className="min-w-0 grow">
                <h3 className="text-base font-semibold tracking-normal break-words">
                  <Link
                    href={`/spending?category=${row.category}&month=${comparison.month}`}
                    className="inline-block py-0.5 underline-offset-4 hover:underline"
                  >
                    {label(row.category)}
                  </Link>
                </h3>
                {note && <p className="text-sm text-ink-soft">{note}</p>}
              </div>
              <p className="shrink-0 text-right">
                <span className="figure text-lg font-bold">
                  {money(row.current_cents, { round: true })}
                </span>
                <span className="figure ml-2 inline-block w-10 text-sm text-ink-soft">
                  {share < 1 ? "<1" : Math.round(share)}%
                </span>
              </p>
            </li>
          );
        })}
      </ul>
      {rows.length > SHOWN_FIRST && (
        <Button look="quiet" className="mt-2 px-0!" onClick={() => setShowAll(!showAll)}>
          {showAll ? "Show fewer" : `Show all ${rows.length} categories`}
        </Button>
      )}
    </>
  );
}

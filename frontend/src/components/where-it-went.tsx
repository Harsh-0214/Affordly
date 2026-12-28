import Link from "next/link";
import { useState } from "react";
import type { Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money } from "@/lib/format";
import { centsOn, type Sides } from "./sides";
import { Button } from "./ui/button";
import { CategoryIcon, Icon } from "./ui/icon";
import { shade, ShareBar } from "./ui/shares";

type Row = Schemas["CategoryChangeRead"];

const SHOWN_FIRST = 5;
const NOTICEABLE_CENTS = 2_000;

/** Said in words, and only when it is big enough to matter. */
function change(row: Row, before: string): string | undefined {
  const size = Math.abs(row.change_cents);
  if (size < NOTICEABLE_CENTS || size * 4 < row.previous_cents) return undefined;
  if (row.previous_cents <= 0) return `Nothing in ${before}`;
  return `${money(size, { round: true })} ${row.change_cents > 0 ? "more" : "less"} than ${before}`;
}

/** Good spending is not a problem, so it says so. A regret stands out. */
function Felt({ sides }: { sides?: Sides }) {
  if (!sides) return null;
  const bad = centsOn(sides, "bad");
  const good = centsOn(sides, "good");
  if (bad > 0) {
    return (
      <span className="mr-3 inline-flex items-center gap-1.5 font-semibold text-stop">
        <Icon name="bad" className="size-4" />
        {money(bad, { round: true })} you regret
      </span>
    );
  }
  if (good * 2 < centsOn(sides, "open") + good || good === 0) return null;
  return (
    <span className="mr-3 inline-flex items-center gap-1.5 font-semibold text-go">
      <Icon name="good" className="size-4" />
      Worth it
    </span>
  );
}

/** Biggest first. The bar is the whole month, cut into the categories listed under it. */
export function WhereItWent({
  comparison,
  before,
  sides = {},
}: {
  comparison: Schemas["ComparisonRead"];
  before: string;
  /** What the person thinks of each category, where they said. */
  sides?: Partial<Record<string, Sides>>;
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
                <p className="text-sm text-ink-soft empty:hidden">
                  <Felt sides={sides[row.category]} />
                  {note}
                </p>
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

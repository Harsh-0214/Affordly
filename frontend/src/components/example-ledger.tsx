import { money } from "@/lib/format";

const MONTHS = ["Jan", "Feb", "Mar", "Apr"];
const ROWS: [string, number[]][] = [
  ["Rent", [165000, 165000, 165000, 165000]],
  ["Groceries", [41200, 38900, 45600, 39800]],
  ["Eating out", [21400, 18800, 36200, 17900]],
  ["Getting around", [15600, 15600, 14100, 16800]],
];
const IN = [420000, 420000, 420000, 445000];
const WENT = MONTHS.map((_, month) => ROWS.reduce((sum, [, cents]) => sum + cents[month]!, 0));
const CELL = "figure px-2 py-2.5 text-right sm:px-3";
const whole = (cents: number) => money(cents, { round: true });

/** A small month table with made-up figures, so a visitor sees the idea before signing up. */
export function ExampleLedger() {
  return (
    <figure className="overflow-hidden rounded-md border border-line-strong bg-surface">
      <table className="w-full border-separate border-spacing-0 text-sm sm:text-base">
        <caption className="sr-only">An example: spending by category for four months</caption>
        <thead>
          <tr className="bg-night text-white">
            <th scope="col" className="px-3 py-3 text-left font-semibold sm:px-5">
              2026
            </th>
            {MONTHS.map((month) => (
              <th key={month} scope="col" className={`${CELL} font-semibold`}>
                {month}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ROWS.map(([name, cents]) => (
            <tr key={name}>
              <th scope="row" className="border-b border-line px-3 text-left font-normal sm:px-5">
                {name}
              </th>
              {cents.map((value, month) => (
                <td key={month} className={`${CELL} border-b border-line`}>
                  {value === 36200 ? (
                    <mark className="-mx-1 rounded-[3px] bg-marker px-1 font-bold text-night">
                      {whole(value)}
                    </mark>
                  ) : (
                    whole(value)
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
        <tfoot className="font-bold">
          <tr>
            <th scope="row" className="px-3 text-left sm:px-5">
              Kept
            </th>
            {IN.map((came, month) => (
              <td key={month} className={`${CELL} text-go`}>
                {whole(came - WENT[month]!)}
              </td>
            ))}
          </tr>
        </tfoot>
      </table>
      <figcaption className="border-t border-line bg-canvas px-3 py-3 text-sm text-ink-soft sm:px-5">
        <strong className="text-ink">Watch out for:</strong> eating out cost $174 more in March than
        in February.
      </figcaption>
    </figure>
  );
}

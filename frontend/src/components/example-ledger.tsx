import { money } from "@/lib/format";
import { CategoryIcon } from "./ui/icon";

const MONTHS = ["Jan", "Feb", "Mar", "Apr"];
const ROWS: [string, string, number[]][] = [
  ["housing", "Rent", [165000, 165000, 165000, 165000]],
  ["groceries", "Groceries", [41200, 38900, 45600, 39800]],
  ["dining", "Eating out", [21400, 18800, 36200, 17900]],
  ["transport", "Getting around", [15600, 15600, 14100, 16800]],
];
const IN = [420000, 420000, 420000, 445000];
const WENT = MONTHS.map((_, month) => ROWS.reduce((sum, [, , cents]) => sum + cents[month]!, 0));
const KEPT = IN.map((came, month) => came - WENT[month]!);
const MOST = Math.max(...KEPT);
const CELL = "figure px-1 text-right last:pr-4 sm:px-3 sm:last:pr-6";
const whole = (cents: number) => money(cents, { round: true });

/** A small month table with made-up figures, so a visitor sees the idea before signing up. */
export function ExampleLedger() {
  return (
    <figure className="overflow-hidden rounded-md bg-surface text-ink shadow-[0_24px_60px_-20px_rgb(10_28_18/0.45)]">
      <table className="w-full border-separate border-spacing-0 text-[0.8125rem] sm:text-base">
        <caption className="sr-only">
          An example: what was kept, and spending by category, for four months
        </caption>
        <thead>
          <tr>
            <th scope="col" className="px-4 pt-5 pb-3 text-left align-bottom sm:px-6">
              <span className="font-semibold">2026</span>
            </th>
            {MONTHS.map((month, place) => (
              <th key={month} scope="col" className={`${CELL} h-40 pt-5 pb-3 align-bottom`}>
                <span
                  aria-hidden
                  className={`ml-auto block w-full max-w-16 origin-bottom animate-lift rounded-[8px] ${
                    place === 3 ? "bg-marker" : "bg-well"
                  }`}
                  style={{
                    height: `${(KEPT[place]! / MOST) * 5}rem`,
                    animationDelay: `${300 + place * 60}ms`,
                  }}
                />
                <span className="mt-2 block font-semibold">{month}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr className="font-bold">
            <th scope="row" className="border-b border-line px-4 pb-3 text-left sm:px-6">
              Kept
            </th>
            {KEPT.map((cents, month) => (
              <td key={month} className={`${CELL} border-b border-line pb-3 text-go`}>
                {whole(cents)}
              </td>
            ))}
          </tr>
          {ROWS.map(([category, name, cents]) => (
            <tr key={name}>
              <th scope="row" className="px-4 py-1.5 text-left font-semibold sm:px-6">
                <span className="flex items-center gap-3">
                  <span className="max-sm:hidden">
                    <CategoryIcon category={category} />
                  </span>
                  {name}
                </span>
              </th>
              {cents.map((value, month) => (
                <td key={month} className={CELL}>
                  {value === 36200 ? (
                    <mark className="-mx-1.5 rounded-full bg-wait-pale px-1.5 py-0.5 font-bold text-wait">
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
      </table>
      <figcaption className="mt-3 border-t border-line px-4 py-4 text-sm text-ink-soft sm:px-6">
        <strong className="text-base text-ink">
          Watch out! You ate out a lot more in March than in February.
        </strong>
        <span className="mt-1 block">
          Try to eat in a little more. Your kitchen misses you, and your wallet will thank you!
        </span>
      </figcaption>
    </figure>
  );
}

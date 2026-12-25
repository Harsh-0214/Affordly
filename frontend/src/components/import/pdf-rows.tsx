import { money } from "@/lib/format";
import type { PdfStatement } from "@/lib/pdf/statement";
import { Icon } from "../ui/icon";

const NOTES = {
  matches: "Every row adds up with the balances printed on your statement.",
  differs:
    "These rows do not add up with the balances on your statement, so we may have misread or missed one. Compare them before you import.",
  none: "Your statement prints no running balance, so we could not check this ourselves. Compare the totals with your statement.",
};

/** Everything read from a PDF, with totals to compare, since a PDF can be misread. */
export function PdfRows({
  statement,
  positiveIsSpending,
}: {
  statement: PdfStatement;
  positiveIsSpending: boolean;
}) {
  const { balanceCheck } = statement;
  const rows = statement.rows.map((row) => {
    const amount = row.amount ?? 0;
    const change = statement.isSplit
      ? (row.in ?? 0) - (row.out ?? 0)
      : positiveIsSpending
        ? -amount
        : amount;
    return { ...row, change };
  });
  const total = (sign: number) =>
    rows.reduce((sum, { change }) => sum + Math.max(sign * change, 0), 0);

  return (
    <section aria-labelledby="pdf-title">
      <h2 id="pdf-title" className="text-lg">
        What we read from your PDF
      </h2>
      <p
        className={`mt-3 flex max-w-2xl items-start gap-3 rounded-sm px-4 py-3 ${
          balanceCheck === "matches" ? "bg-go-pale text-go" : "bg-wait-pale text-wait"
        }`}
      >
        <Icon
          name={balanceCheck === "matches" ? "check" : "clock"}
          className="mt-0.5 size-5 shrink-0"
        />
        {NOTES[balanceCheck]}
      </p>
      <dl className="my-5 flex flex-wrap gap-x-10 gap-y-3">
        {[
          ["Rows", String(rows.length)],
          ["Money out", money(total(-1))],
          ["Money in", money(total(1))],
        ].map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm text-ink-soft">{label}</dt>
            <dd className="figure text-xl font-bold">{value}</dd>
          </div>
        ))}
      </dl>
      <div
        role="region"
        aria-labelledby="pdf-title"
        tabIndex={0}
        className="max-h-96 overflow-auto rounded-md bg-surface"
      >
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 bg-mint">
            <tr>
              <th scope="col" className="px-4 py-3">
                Date
              </th>
              <th scope="col" className="px-4 py-3">
                Description
              </th>
              <th scope="col" className="px-4 py-3 text-right">
                Amount
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={index} className="border-t border-line">
                <td className="px-4 py-2 whitespace-nowrap">{row.date}</td>
                <td className="px-4 py-2 break-words">{row.description}</td>
                <td className="figure px-4 py-2 text-right whitespace-nowrap">
                  {row.change > 0 && "+"}
                  {money(row.change)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

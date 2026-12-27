"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useCategories } from "@/lib/categories";
import { money, monthShortYear } from "@/lib/format";
import { monthCsv } from "@/lib/month-csv";
import { useMonths } from "@/lib/period";
import { Button, buttonClass } from "./ui/button";
import { EmptyState, LoadFailed, Loading } from "./ui/feedback";
import { Icon } from "./ui/icon";
import { PageHeader } from "./ui/page";

const sum = (values: number[]) => values.reduce((total, value) => total + value, 0);
const NAME = "sticky left-0 z-10 border-r border-line bg-surface px-3 text-left sm:px-4";
const NUMBER = "figure h-12 px-3 text-right whitespace-nowrap";

/** Only what stands out is coloured: a tenth above usual or more, and darkest at double. */
function shade(cents: number, usual: number): string | undefined {
  const above = usual > 0 ? cents / usual - 1 : 0;
  if (above < 0.1) return undefined;
  return `color-mix(in oklab, var(--color-chart) ${Math.round(12 + Math.min(above, 1) * 30)}%, transparent)`;
}

/** The newest months sit at the right, so that is where the table starts. */
function showNewest(node: HTMLElement | null) {
  if (node) node.scrollLeft = node.scrollWidth;
}

function download(name: string, text: string) {
  // The mark at the front lets Excel read accents.
  const url = URL.createObjectURL(new Blob(["\uFEFF", text], { type: "text/csv" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: name });
  link.click();
  URL.revokeObjectURL(url);
}

function TotalRow({
  name,
  cents,
  tone,
  lead,
}: {
  name: ReactNode;
  cents: number[];
  tone?: (value: number) => string;
  lead?: boolean;
}) {
  const total = sum(cents);
  const line = lead ? "border-t-2 border-line-strong" : "border-t border-line";
  return (
    <tr className="font-bold">
      <th scope="row" className={`${NAME} ${line} h-11`}>
        {name}
      </th>
      {[...cents, total / cents.length, total].map((value, index) => (
        <td key={index} className={`${NUMBER} ${line} ${tone?.(value) ?? ""}`}>
          {money(value, { round: true })}
        </td>
      ))}
    </tr>
  );
}

/** Every category against every month, the way a budget spreadsheet looks. */
export function Months() {
  const { data, error, mutate } = useMonths();
  const { label } = useCategories();
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your months" />;
  const { months, rows, in_cents: came, out_cents: went } = data;
  if (months.length === 0) {
    return (
      <>
        <PageHeader title="Month by month" />
        <EmptyState
          title="No months yet"
          action={
            <Link href="/import" className={buttonClass()}>
              Import files
            </Link>
          }
        >
          <p>Import your statements and each month gets its own column.</p>
        </EmptyState>
      </>
    );
  }
  const kept = came.map((cents, index) => cents - went[index]!);

  const save = () =>
    download(
      "affordly-months.csv",
      monthCsv(months, [
        ...rows.map(({ category, cents }) => ({ name: label(category), cents })),
        { name: "Money out", cents: went },
        { name: "Money in", cents: came },
        { name: "Kept", cents: kept },
      ]),
    );

  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-x-6">
        <PageHeader title="Month by month">
          All your months side by side. A coloured cell cost more than usual for that category.
          Press any number to see what is behind it.
        </PageHeader>
        <div className="mb-7 flex flex-wrap gap-3">
          <Link href="/recap" className={buttonClass("secondary")}>
            <Icon name="months" />
            Monthly recap
          </Link>
          <Link href="/recap/year" className={buttonClass("secondary")}>
            <Icon name="star" />
            Yearly recap
          </Link>
          <Button look="secondary" onClick={save}>
            <Icon name="import" />
            Download for Excel
          </Button>
        </div>
      </div>
      <div
        role="region"
        aria-label="Spending by category and month"
        tabIndex={0}
        ref={showNewest}
        className="animate-rise overflow-x-auto rounded-md bg-surface"
      >
        <table className="w-full border-separate border-spacing-0 text-sm sm:text-base">
          <thead>
            <tr>
              <th scope="col" className={`${NAME} h-12`}>
                Category
              </th>
              {months.map((month) => (
                <th key={month} scope="col" className="p-0">
                  <Link
                    href={`/overview?month=${month}`}
                    aria-label={`${monthShortYear(month)}, open the overview`}
                    className="flex h-12 items-center justify-end px-3 whitespace-nowrap underline decoration-line-strong underline-offset-4 -outline-offset-3 hover:decoration-ink"
                  >
                    {monthShortYear(month)}
                  </Link>
                </th>
              ))}
              <th scope="col" className={NUMBER}>
                Average
              </th>
              <th scope="col" className={NUMBER}>
                Total
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ category, cents }) => {
              const total = sum(cents);
              const usual = total / months.length;
              return (
                <tr key={category}>
                  <th scope="row" className={`${NAME} max-w-36 border-t font-normal sm:max-w-none`}>
                    {label(category)}
                  </th>
                  {cents.map((value, index) => (
                    <td
                      key={months[index]}
                      className="border-t border-line p-0"
                      style={{ backgroundColor: shade(value, usual) }}
                    >
                      {value === 0 ? (
                        <span className={`${NUMBER} flex items-center justify-end text-ink-soft`}>
                          0
                        </span>
                      ) : (
                        <Link
                          href={`/spending?category=${category}&month=${months[index]}`}
                          aria-label={`${label(category)}, ${monthShortYear(months[index]!)}: ${money(value, { round: true })}`}
                          className={`${NUMBER} flex items-center justify-end -outline-offset-3 hover:underline`}
                        >
                          {money(value, { round: true })}
                        </Link>
                      )}
                    </td>
                  ))}
                  <td className={`${NUMBER} border-t border-line text-ink-soft`}>
                    {money(usual, { round: true })}
                  </td>
                  <td className={`${NUMBER} border-t border-line font-bold`}>
                    {money(total, { round: true })}
                  </td>
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            <TotalRow name="Money out" cents={went} lead />
            <TotalRow name="Money in" cents={came} tone={() => "text-go"} />
            <TotalRow name="Kept" cents={kept} tone={(value) => (value < 0 ? "text-stop" : "")} />
          </tfoot>
        </table>
      </div>
    </>
  );
}

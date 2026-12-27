/** One line of the table: a name, a number for each month, and the total. In cents. */
export type GridLine = { name: string; cents: number[] };

/** A name that starts like a formula would run when a spreadsheet opens it. */
function cell(text: string): string {
  const safe = /^[=+\-@\t\r]/.test(text) ? `'${text}` : text;
  return /[",\n]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
}

export function monthCsv(months: string[], lines: GridLine[]): string {
  const rows = lines.map(({ name, cents }) =>
    [cell(name), ...cents, cents.reduce((sum, value) => sum + value, 0)]
      .map((value) => (typeof value === "number" ? (value / 100).toFixed(2) : value))
      .join(","),
  );
  return [["Category", ...months, "Total"].join(","), ...rows].join("\r\n");
}

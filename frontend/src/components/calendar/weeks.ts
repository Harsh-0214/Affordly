import { daysInMonth } from "@/lib/format";

/** The days of a month in rows of seven from Sunday. Null is a day of another month. */
export function weeksOf(month: string): (string | null)[][] {
  const start = new Date(`${month}-01T00:00:00Z`).getUTCDay();
  const days = Array.from(
    { length: daysInMonth(month) },
    (_, day) => `${month}-${String(day + 1).padStart(2, "0")}`,
  );
  const cells = [...Array<null>(start).fill(null), ...days];
  while (cells.length % 7) cells.push(null);
  return Array.from({ length: cells.length / 7 }, (_, row) => cells.slice(row * 7, row * 7 + 7));
}

export function nextMonth(month: string): string {
  const [year = 0, number = 1] = month.split("-").map(Number);
  return number === 12 ? `${year + 1}-01` : `${year}-${String(number + 1).padStart(2, "0")}`;
}

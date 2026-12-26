const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
const MONTH =
  "(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\\.?";
const YEAR = "((?:19|20)\\d{2})";

const MONTH_FIRST = `${MONTH}[ -]?(\\d{1,2})(?:,? ${YEAR}|/(\\d{2})(?!\\d))?`;
const DAY_FIRST = `(\\d{1,2})[ -]?${MONTH}(?:,?[ -]${YEAR})?`;
const YEAR_FIRST = `${YEAR}[-/](\\d{2})[-/](\\d{2})`;
/** 03/04/2026 could be March or April, so it is left as written and the person is asked. */
const UNCLEAR = "\\d{1,2}/\\d{1,2}/\\d{4}|\\d{1,2}-\\d{1,2}-\\d{4}";

export type PrintedDate =
  { month: number; day: number; year: number | null } | { asPrinted: string };

const pad = (value: number) => String(value).padStart(2, "0");

export function isoDate(year: number, month: number, day: number): string | null {
  const date = new Date(Date.UTC(year, month - 1, day));
  return date.getUTCMonth() === month - 1 ? `${year}-${pad(month)}-${pad(day)}` : null;
}

function monthNumber(name = ""): number {
  return MONTHS.indexOf(name.slice(0, 3).toLowerCase()) + 1;
}

function fromParts(match: RegExpExecArray, style: "month" | "day" | "year"): PrintedDate {
  const [, first, second, year, shortYear] = match;
  if (style === "year") return { year: Number(first), month: Number(second), day: Number(year) };
  const [month, day] = style === "month" ? [first, second] : [second, first];
  const fullYear = year ? Number(year) : shortYear ? 2000 + Number(shortYear) : null;
  return { month: monthNumber(month), day: Number(day), year: fullYear };
}

const STYLES = [
  ["month", MONTH_FIRST],
  ["day", DAY_FIRST],
  ["year", YEAR_FIRST],
] as const;

/** The date that starts at this word, and how many words it takes up. */
export function dateAt(
  words: string[],
  start: number,
): { date: PrintedDate; count: number } | null {
  for (let count = 3; count > 0; count--) {
    if (start + count > words.length) continue;
    const text = words
      .slice(start, start + count)
      .join(" ")
      .replace(/,$/, "");
    if (new RegExp(`^(?:${UNCLEAR})$`).test(text)) return { date: { asPrinted: text }, count };
    for (const [style, pattern] of STYLES) {
      const match = new RegExp(`^${pattern}$`, "i").exec(text);
      if (match) return { date: fromParts(match, style), count };
    }
  }
  return null;
}

function datesWithYear(line: string): string[] {
  return STYLES.flatMap(([style, pattern]) =>
    [...line.matchAll(new RegExp(`\\b${pattern}\\b`, "gi"))].flatMap((match) => {
      const date = fromParts(match, style);
      if ("asPrinted" in date || date.year === null) return [];
      return isoDate(date.year, date.month, date.day) ?? [];
    }),
  );
}

/**
 * The latest date the statement gives for itself. Rows often leave the year out, and none of them
 * can be much later than this.
 */
export function statementEnd(lines: string[], today: string): string | null {
  const latest = (candidates: string[]) =>
    candidates
      .flatMap(datesWithYear)
      .filter((date) => date <= today)
      .sort()
      .at(-1) ?? null;
  return latest(lines.filter((line) => /statement|period|\bto\b/i.test(line))) ?? latest(lines);
}

/** Banks sometimes list a purchase dated a few days after the statement ends. */
const DAYS_LATE = 7;

/** A row's date as year-month-day, or as printed when only the person can tell what it means. */
export function resolveDate(date: PrintedDate, end: string | null): string | null {
  if ("asPrinted" in date) return date.asPrinted;
  if (date.year !== null) return isoDate(date.year, date.month, date.day);
  if (end === null) return null;
  const last = new Date(`${end}T00:00:00Z`);
  last.setUTCDate(last.getUTCDate() + DAYS_LATE);
  const latest = last.toISOString().slice(0, 10);
  const endYear = Number(end.slice(0, 4));
  for (const year of [endYear + 1, endYear, endYear - 1]) {
    const day = isoDate(year, date.month, date.day);
    if (day && day <= latest) return day;
  }
  return null;
}

const wholeDollars = new Intl.NumberFormat("en-CA", { maximumFractionDigits: 0 });

/** Cents to text, using integer steps only. */
export function money(cents: number, options: { round?: boolean } = {}): string {
  const sign = cents < 0 ? "-" : "";
  const size = Math.abs(cents);
  if (options.round) return `${sign}$${wholeDollars.format(Math.round(size / 100))}`;
  const dollars = Math.floor(size / 100);
  return `${sign}$${wholeDollars.format(dollars)}.${String(size % 100).padStart(2, "0")}`;
}

/** What someone typed to cents, or null if it is not a clear amount. */
export function parseMoney(text: string): number | null {
  const cleaned = text.replace(/[$\s]/g, "");
  if (!/^(\d{1,9}|\d{1,3}(,\d{3}){1,2})(\.\d{0,2})?$/.test(cleaned)) return null;
  const [dollars = "0", cents = ""] = cleaned.replaceAll(",", "").split(".");
  return Number(dollars) * 100 + Number(cents.padEnd(2, "0"));
}

export function moneyInputValue(cents: number | null | undefined): string {
  if (cents == null) return "";
  return cents % 100 === 0 ? String(cents / 100) : money(cents).replace(/[$,]/g, "");
}

/** "4.59" or "4.59%" to hundredths of a percent, or null if it is not a clear rate. */
export function parseRate(text: string): number | null {
  const match = /^(\d{1,2})(?:\.(\d{1,2}))?%?$/.exec(text.replace(/\s/g, ""));
  if (!match) return null;
  return Number(match[1]) * 100 + Number((match[2] ?? "").padEnd(2, "0"));
}

export function rate(bps: number): string {
  return `${Math.floor(bps / 100)}.${String(bps % 100).padStart(2, "0")}%`;
}

function calendarDate(isoDate: string): Date {
  const [year = 0, month = 1, day = 1] = isoDate.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day));
}

function dateFormat(options: Intl.DateTimeFormatOptions): (isoDate: string) => string {
  const format = new Intl.DateTimeFormat("en-CA", { timeZone: "UTC", ...options });
  return (isoDate) => format.format(calendarDate(isoDate));
}

export const shortDate = dateFormat({ month: "short", day: "numeric" });
export const longDate = dateFormat({ month: "long", day: "numeric", year: "numeric" });
export const weekday = dateFormat({ weekday: "long" });
const monthAndDay = dateFormat({ month: "long", day: "numeric" });
export const monthName = dateFormat({ month: "long" });
export const monthAndYear = dateFormat({ month: "long", year: "numeric" });
export const monthShort = dateFormat({ month: "short" });
export const monthShortYear = dateFormat({ month: "short", year: "2-digit" });

/** Today where this person is, as year-month-day. */
export function today(): string {
  return new Intl.DateTimeFormat("sv-SE").format(new Date());
}

/** Leaves the year out when there is no doubt which one it is. */
export function nearDate(isoDate: string, now = today()): string {
  const days = (Date.parse(now) - Date.parse(isoDate)) / 86_400_000;
  return Math.abs(days) < 300 ? monthAndDay(isoDate) : longDate(isoDate);
}

export function daysInMonth(month: string): number {
  const [year = 0, number = 1] = month.split("-").map(Number);
  return new Date(Date.UTC(year, number, 0)).getUTCDate();
}

export function plural(count: number, one: string, many = `${one}s`): string {
  return `${wholeDollars.format(count)} ${count === 1 ? one : many}`;
}

/** Bank text is in capitals. Title case is easier to read. */
export function readable(text: string): string {
  return text
    .toLowerCase()
    .replace(/(^|[\s(&/-])\p{L}/gu, (match) => match.toUpperCase())
    .replace(/\b(on|qc|bc|ab|mb|sk|ns|nb|nl|pe)$/i, (province) => province.toUpperCase());
}

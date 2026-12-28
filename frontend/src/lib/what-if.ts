const MAX_MONTHS = 600;

/** Whole months until a goal is covered. Null if that never happens, or takes over fifty years. */
export function monthsToCover(remainingCents: number, monthlyCents: number): number | null {
  if (remainingCents <= 0) return 0;
  if (monthlyCents <= 0) return null;
  const months = Math.ceil(remainingCents / monthlyCents);
  return months <= MAX_MONTHS ? months : null;
}

/** The first day of the month that is this many months after the given day. */
export function monthAfter(isoDate: string, months: number): string {
  const [year = 0, month = 1] = isoDate.split("-").map(Number);
  const place = year * 12 + month - 1 + months;
  return `${Math.floor(place / 12)}-${String((place % 12) + 1).padStart(2, "0")}-01`;
}

import type { Line, Word } from "./page-text";

export type Amount = Word & { cents: number };

const AMOUNT = /^([-–−+(]?)\$?([-–−]?)(\d{1,3}(?:,\d{3})+|\d+)\.(\d{2})(\)?)(-|CR|DR|OD)?$/i;
const MINUS = /^[-–−]\$?$/;
const MARK = /^(-|CR|DR|OD)$/i;

/** Cents, or null if this is not money. CR lowers what is owed on a card but raises a bank balance. */
export function readCents(text: string, isBalance = false): number | null {
  const match = AMOUNT.exec(text);
  if (!match) return null;
  const [, lead = "", inner = "", dollars = "", cents = "", close, mark = ""] = match;
  if ((lead === "(") !== (close === ")")) return null;
  const size = Number(dollars.replaceAll(",", "")) * 100 + Number(cents);
  const letters = mark.toUpperCase();
  const lowers = isBalance ? ["-", "DR", "OD"] : ["-", "CR"];
  const isNegative = !["", "+"].includes(lead + inner) || lowers.includes(letters);
  return isNegative ? -size : size;
}

/** Joins a minus sign or a CR printed a little apart from its number. */
export function joinSigns(line: Line): Line {
  const joined: Line = [];
  for (const word of line) {
    const previous = joined.at(-1);
    const gap = previous ? word.left - previous.right : Infinity;
    const isSplit =
      previous &&
      gap < word.size &&
      ((MINUS.test(previous.text) && AMOUNT.test(word.text)) ||
        (MARK.test(word.text) && AMOUNT.test(previous.text)));
    if (isSplit) {
      previous.text += word.text;
      previous.right = word.right;
    } else joined.push({ ...word });
  }
  return joined;
}

/** Cents as plain digits, for the table we send to be imported. */
export function centsToText(cents: number): string {
  const size = Math.abs(cents);
  return `${cents < 0 ? "-" : ""}${Math.floor(size / 100)}.${String(size % 100).padStart(2, "0")}`;
}

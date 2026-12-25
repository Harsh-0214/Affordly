import { readCents } from "./amounts";
import { dateAt } from "./dates";
import { type Line, textOf, type Word } from "./page-text";

type Role = "date" | "text" | "category" | "out" | "in" | "balance" | "amount";
type Column = { role: Role; left: number; right: number };
export type Columns = Partial<Record<Role, Column>>;

const ROLES: [Role, RegExp][] = [
  ["date", /\bdates?\b/i],
  ["category", /\bcategor/i],
  ["out", /withdr|debit|deducted|(paid|money) out/i],
  ["in", /deposit|credit|added|(paid|money) in/i],
  ["balance", /\bbalance\b/i],
  ["amount", /\bamount/i],
  ["text", /descri|transaction|details|activity|particulars/i],
];

/** How far an amount may sit from its heading, in points. */
const REACH = 60;

const overlaps = (a: Word, b: Word) => a.left < b.right && a.right > b.left;

/** Joins words with an ordinary space between them, so each piece is one heading. */
function toPieces(line: Line): Word[] {
  const pieces: Word[] = [];
  for (const word of line) {
    const previous = pieces.at(-1);
    if (previous && word.left - previous.right < 0.6 * word.size) {
      previous.text += ` ${word.text}`;
      previous.right = word.right;
    } else pieces.push({ ...word });
  }
  return pieces;
}

/** Headings often wrap, so pieces that sit above each other are read as one column. */
function headingsNear(lines: Line[], index: number): Column[] {
  const line = lines[index] ?? [];
  const anchor = line[0];
  if (!anchor) return [];
  const headings = toPieces(line);
  for (const other of [lines[index - 2], lines[index - 1], lines[index + 1], lines[index + 2]]) {
    const first = other?.[0];
    if (!first || Math.abs(first.bottom - anchor.bottom) > 2.6 * anchor.size) continue;
    if (startsWithDate(other) || other.some((word) => readCents(word.text) !== null)) continue;
    for (const piece of toPieces(other)) {
      const under = headings.filter((heading) => overlaps(heading, piece));
      const heading = under[0];
      // A title above the table spans several columns and belongs to none.
      if (under.length > 1) continue;
      if (heading) {
        heading.text += ` ${piece.text}`;
        heading.left = Math.min(heading.left, piece.left);
        heading.right = Math.max(heading.right, piece.right);
      } else headings.push(piece);
    }
  }
  return headings.flatMap(({ text, left, right }) => {
    const role = ROLES.find(([, pattern]) => pattern.test(text))?.[0];
    return role ? [{ role, left, right }] : [];
  });
}

export function startsWithDate(line: Line): boolean {
  return (
    dateAt(
      line.map((word) => word.text),
      0,
    ) !== null
  );
}

/** The columns, if this line is the heading of a table of transactions. */
export function columnsAt(lines: Line[], index: number): Columns | null {
  const line = lines[index] ?? [];
  if (!/\bdates?\b/i.test(textOf(line)) || startsWithDate(line)) return null;
  const columns: Columns = {};
  for (const heading of headingsNear(lines, index)) columns[heading.role] ??= heading;
  if (columns.out && columns.in) delete columns.amount;
  else {
    delete columns.out;
    delete columns.in;
  }
  return columns.out || columns.amount ? columns : null;
}

/** Which money column an amount belongs to, or null if it is only part of the description. */
export function moneyColumn(
  word: Word,
  columns: Columns,
): "out" | "in" | "balance" | "amount" | null {
  let best: "out" | "in" | "balance" | "amount" | null = null;
  let nearest = REACH;
  for (const role of ["out", "in", "balance", "amount"] as const) {
    const column = columns[role];
    if (!column) continue;
    const gap = Math.max(column.left - word.right, word.left - column.right, 0);
    const offset = Math.abs(column.left + column.right - word.left - word.right) / 2;
    // Overlapping two headings is common, so the closer centre settles it.
    const distance = gap > 0 ? gap + offset / 10 : offset / 100;
    if (distance < nearest) {
      nearest = distance;
      best = role;
    }
  }
  return best;
}

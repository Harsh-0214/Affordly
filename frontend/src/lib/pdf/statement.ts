import { centsToText, joinSigns, readCents } from "./amounts";
import { type Columns, columnsAt, moneyColumn, startsWithDate } from "./columns";
import { dateAt, type PrintedDate, resolveDate, statementEnd } from "./dates";
import { type Line, textOf, toLines, type Word } from "./page-text";

/** Exactly one of amount, out and in is set. Out and in are never negative. */
export type PdfRow = {
  date: string;
  description: string;
  amount: number | null;
  out: number | null;
  in: number | null;
  balance: number | null;
};

export type PdfStatement = {
  rows: PdfRow[];
  isSplit: boolean;
  /** How the rows compare with the balances printed on the statement. */
  balanceCheck: "matches" | "differs" | "none";
  /** What the account holds, or the card owes, after the last row. Only if the rows add up to it. */
  closing: { cents: number; date: string } | null;
  /** Lines that look like transactions but could not be read, as printed. */
  missed: string[];
};

export class PdfProblem extends Error {}

type Found = Omit<PdfRow, "date"> & { date: PrintedDate; left: number; bottom: number };
type Cells = {
  date: PrintedDate | null;
  words: Word[];
  money: Partial<Record<"out" | "in" | "balance" | "amount", number>>;
  /** Something sits where the amount belongs, but it is not written as money. */
  hasOddAmount: boolean;
};

/** Balance and total lines. "New Balance" and "Total" also start shop names, so those need more. */
const NOT_A_ROW =
  /^(opening|closing|starting|ending|previous) (balance|totals?)\b|^balance (brought |carried )?forward|^(new balance|(sub-?)?totals?)\W*($|(for|of|on|as|from|to|this|new|your|amount|balance|due|owing|payments?|purchases?|deposits?|withdrawals?|credits?|debits?|charges?|fees?|interest|transactions?|activity|account|card)\b)/i;

/** Page numbers and notes printed under a table. */
const PAGE_NOTE =
  /^(page )?\d+ (of|\/) \d+\b|^page \d+\b|^important (information|notice)|^please (check|review|see|tell)|^continued\b|account statement\b/i;
const FRENCH = /\b(retraits?|solde|relev[ée]|d[ée]p[ôo]ts?)\b/i;

/** With no heading to go by, a row is a date, some text and one amount at the end. */
function readPlainRow(line: Line): Cells | null {
  const last = line.at(-1);
  const cents = last && readCents(last.text);
  if (cents == null || !startsWithDate(line)) return null;
  const cells = readCells(line.slice(0, -1), {});
  return { ...cells, money: { amount: cents } };
}

function readCells(line: Line, columns: Columns): Cells {
  const texts = line.map((word) => word.text);
  const money: Cells["money"] = {};
  const taken = new Set<number>();
  let hasOddAmount = false;
  let edge = columns.category?.left ?? Infinity;
  line.forEach((word, index) => {
    const role = moneyColumn(word, columns);
    const cents = role && readCents(word.text, role === "balance");
    if (
      role &&
      role !== "balance" &&
      index === line.length - 1 &&
      /^[-–−]?\$?\d+$/.test(word.text)
    ) {
      const column = columns[role];
      hasOddAmount = Boolean(column && word.right > column.left && word.left < column.right);
    }
    if (!role || cents == null || money[role] !== undefined) return;
    money[role] = cents;
    taken.add(index);
    edge = Math.min(edge, word.left);
  });

  let date: PrintedDate | null = null;
  const takeDate = (start: number) => {
    const found = dateAt(texts, start);
    if (!found) return start;
    date ??= found.date;
    for (let i = start; i < start + found.count; i++) taken.add(i);
    return start + found.count;
  };
  const afterDate = takeDate(0);
  if (afterDate > 0) takeDate(afterDate);
  else if (/^\d{1,4}$/.test(texts[0] ?? "") && dateAt(texts, 1)) {
    taken.add(0);
    takeDate(takeDate(1));
  } else if (columns.date) {
    const { left, right } = columns.date;
    const start = line.findIndex((word) => word.right > left - 10 && word.left < right + 10);
    if (start > 0) takeDate(start);
  }
  const words = line.filter((word, index) => !taken.has(index) && word.left < edge - 1);
  return { date, words: words.filter((word) => word.text !== "$"), money, hasOddAmount };
}

/** Whether the bank prints the amount on a payment's last line, not beside its date. */
function amountComesLast(lines: Cells[]): boolean {
  const dated = lines.filter(({ date, words }) => date && words.length > 0);
  const bare = dated.filter(({ money }) => Object.keys(money).length === 0);
  // One stray note with a date is not a pattern.
  return bare.length * 5 > dated.length;
}

type Table = { columns: Columns; lines: { cells: Cells; bottom: number; size: number }[] };

/** Splits the pages into tables, each read with the headings above it. */
function findTables(pages: Line[][]): Table[] {
  const tables: Table[] = [];
  for (const lines of pages) {
    const headings = lines.map((_, index) => columnsAt(lines, index));
    const firstHeading = headings.findIndex(Boolean);
    lines.forEach((line, index) => {
      const columns = headings[index];
      if (columns) {
        tables.push({ columns, lines: [] });
        return;
      }
      const table = tables.at(-1);
      const first = line[0];
      if (!table || !first) return;
      const cells = readCells(line, table.columns);
      // The bank's address and title at the top of a new page are not part of the last row.
      const { out, in: into, amount } = cells.money;
      const hasAmount = (out ?? into ?? amount) !== undefined;
      if (index < firstHeading && !hasAmount && !startsWithDate(line)) return;
      if (!hasAmount && PAGE_NOTE.test(textOf(line))) {
        table.lines.push({ cells: { ...cells, date: null, words: [] }, bottom: -1, size: 0 });
        return;
      }
      table.lines.push({ cells, bottom: first.bottom, size: first.size });
    });
  }
  return tables;
}

/** Reads every page as one list, since a new page can start partway through a day. */
function readBankTables(tables: Table[]): { rows: Found[]; opening: number | null } {
  const lines = tables.flatMap((table) => table.lines);
  const rows: Found[] = [];
  const waitsForAmount = amountComesLast(lines.map((line) => line.cells));
  let opening: number | null = null;
  let date: PrintedDate | null = null;
  let waiting: Word[] = [];
  for (const { cells, bottom, size } of lines) {
    const { money, words } = cells;
    const text = textOf(words);
    date = cells.date ?? date;
    if (NOT_A_ROW.test(text) || (money.out !== undefined && money.in !== undefined)) {
      if (rows.length === 0) opening ??= money.balance ?? null;
      waiting = [];
      continue;
    }
    if (money.out !== undefined || money.in !== undefined) {
      const all = [...waiting, ...words];
      waiting = [];
      if (!date || all.length === 0) continue;
      rows.push({
        date,
        description: textOf(all),
        amount: null,
        out: money.out === undefined ? null : Math.abs(money.out),
        in: money.in === undefined ? null : Math.abs(money.in),
        balance: money.balance ?? null,
        left: all[0]?.left ?? 0,
        bottom,
      });
      continue;
    }
    if (bottom < 0) {
      // Nothing below a page note belongs to the row above it.
      const last = rows.at(-1);
      if (last) last.bottom = -Infinity;
      continue;
    }
    if (words.length === 0 || money.balance !== undefined) continue;
    const previous = rows.at(-1);
    if (waitsForAmount) waiting = cells.date ? words : [...waiting, ...words].slice(-30);
    else if (previous && !cells.date && follows(previous, words, bottom, size)) {
      previous.description += ` ${text}`;
      previous.bottom = bottom;
    }
  }
  return { rows, opening };
}

/** A second line of description starts under the first, with no gap. */
function follows(row: Found, words: Word[], bottom: number, size: number): boolean {
  const drop = row.bottom - bottom;
  return drop > 0 && drop < 2 * size && Math.abs((words[0]?.left ?? 0) - row.left) < 3 * size;
}

function readSingleAmountRow(cells: Cells): Found[] {
  const { date, words, money } = cells;
  const description = textOf(words);
  if (!date || !description || !money.amount || NOT_A_ROW.test(description)) return [];
  return [
    {
      date,
      description,
      amount: money.amount,
      out: null,
      in: null,
      balance: money.balance ?? null,
      left: 0,
      bottom: 0,
    },
  ];
}

/** Whether each printed balance is the one before plus the rows between. Null if there are too few. */
function balancesAgree(rows: PdfRow[], sign: number, opening: number | null): boolean | null {
  let running = opening;
  let compared = false;
  for (const row of rows) {
    if (running !== null) {
      running += row.amount !== null ? sign * row.amount : (row.in ?? 0) - (row.out ?? 0);
    }
    if (row.balance === null) continue;
    if (running !== null) {
      if (running !== row.balance) return false;
      compared = true;
    }
    running = row.balance;
  }
  return compared || null;
}

/** Banks list rows oldest or newest first, and show spending as plus or minus, so try each way. */
function checkBalances(rows: PdfRow[], opening: number | null): PdfStatement["balanceCheck"] {
  const results = [rows, [...rows].reverse()].flatMap((ordered) =>
    [1, -1].map((sign) => balancesAgree(ordered, sign, opening)),
  );
  if (results.includes(true)) return "matches";
  return results.includes(false) ? "differs" : "none";
}

const PREVIOUS_BALANCE = /^(your )?(previous|opening|last)( statement| account)? balance\b/i;
const NEW_BALANCE = /^(your )?(new|closing|current|statement)( statement| account)? balance\b/i;

/** The first amount after a label such as "New balance", wherever it is on the statement. */
function labelled(lines: Line[], label: RegExp): number | null {
  for (const line of lines) {
    for (let start = 0; start < line.length; start++) {
      if (!label.test(textOf(line.slice(start, start + 4)))) continue;
      for (const word of line.slice(start + 1)) {
        const cents = readCents(word.text);
        if (cents !== null) return cents;
      }
    }
  }
  return null;
}

/** A card prints what was owed before and after, and the rows have to explain the difference. */
function checkCard(lines: Line[], rows: PdfRow[]): { closing: number | null; fits: boolean } {
  const before = labelled(lines, PREVIOUS_BALANCE);
  const closing = labelled(lines, NEW_BALANCE);
  if (before === null || closing === null) return { closing: null, fits: false };
  const change = rows.reduce((sum, { amount }) => sum + (amount ?? 0), 0);
  return { closing, fits: before + change === closing };
}

/** The balance after the newest row, when that row prints one. */
function lastBalance(rows: PdfRow[]): number | null {
  const [first, last] = [rows[0], rows.at(-1)];
  if (!first || !last) return null;
  const isNewestFirst = first.date > last.date;
  const ordered = isNewestFirst ? [...rows].reverse() : rows;
  let running: number | null = null;
  for (const row of ordered) {
    if (row.balance !== null) running = row.balance;
    else if (running !== null && row.amount === null) running += (row.in ?? 0) - (row.out ?? 0);
    else running = null;
  }
  return running;
}

/** Turns the text of a statement's pages into rows. `today` is year-month-day. */
export function readStatement(pages: Word[][], today: string): PdfStatement {
  if (pages.every((words) => words.length < 5)) {
    throw new PdfProblem(
      "This PDF is a picture of a statement, so there is no text to read. Download the original from your bank, or use a CSV file.",
    );
  }
  const lines = pages.map((words) => toLines(words).map(joinSigns));
  const tables = findTables(lines);
  const { rows: split, opening } = readBankTables(tables.filter((table) => table.columns.out));
  const single = tables
    .filter((table) => table.columns.amount)
    .flatMap((table) => table.lines.flatMap((line) => readSingleAmountRow(line.cells)));
  const isSplit = split.length >= single.length && split.length > 0;
  let found = isSplit ? split : single;
  if (found.length === 0) {
    found = lines.flat().flatMap((line) => {
      const cells = readPlainRow(line);
      return cells ? readSingleAmountRow(cells) : [];
    });
  }

  const end = statementEnd(lines.flat().map(textOf), today);
  const needsYear = found.some(({ date }) => "year" in date && date.year === null);
  if (needsYear && end === null) {
    throw new PdfProblem(
      "We could not find which year this statement is for. Use a CSV file from your bank instead.",
    );
  }
  const missed = tables
    .flatMap((table) => table.lines)
    .filter(({ cells }) => cells.date && cells.hasOddAmount && !Object.keys(cells.money).length)
    .map(({ cells }) => textOf(cells.words));
  const rows = found.flatMap(({ date, description, amount, out, in: into, balance }) => {
    const resolved = resolveDate(date, end);
    if (!resolved) missed.push(description);
    return resolved ? [{ date: resolved, description, amount, out, in: into, balance }] : [];
  });
  if (rows.length === 0) {
    if (FRENCH.test(lines.flat().map(textOf).join(" "))) {
      throw new PdfProblem(
        "This statement looks French, and we can only read PDFs in English for now. Use a CSV file from your bank instead.",
      );
    }
    throw new PdfProblem(
      "We could not find a list of transactions in that PDF. Use a CSV file from your bank instead.",
    );
  }
  let balanceCheck = checkBalances(rows, opening);
  let cents = balanceCheck === "matches" ? lastBalance(rows) : null;
  if (balanceCheck === "none" && !isSplit) {
    const card = checkCard(lines.flat(), rows);
    if (card.fits) {
      balanceCheck = "matches";
      cents = card.closing;
    }
  }
  const newest =
    rows
      .map((row) => row.date)
      .sort()
      .at(-1) ?? "";
  // A balance below zero is not something an account can store, and an unclear date is no use.
  const isUsable = cents !== null && cents >= 0 && /^\d{4}-/.test(newest) && newest <= today;
  const closing = isUsable && cents !== null ? { cents, date: newest } : null;
  return { rows, isSplit, balanceCheck, closing, missed };
}

/** The rows as CSV, so a PDF goes through the same checks as any other file. */
export function toCsv({ rows, isSplit }: PdfStatement): string {
  const cell = (text: string) => `"${text.replaceAll('"', '""')}"`;
  const cents = (value: number | null) => (value === null ? "" : centsToText(value));
  const header = isSplit ? "Date,Description,Money out,Money in" : "Date,Description,Amount";
  const body = rows.map((row) =>
    [
      cell(row.date),
      cell(row.description),
      ...(isSplit ? [cents(row.out), cents(row.in)] : [cents(row.amount)]),
    ].join(","),
  );
  return [header, ...body].join("\n");
}

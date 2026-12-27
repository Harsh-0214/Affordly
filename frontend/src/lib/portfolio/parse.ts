export type Currency = "CAD" | "USD";

/** A word found in a picture, with its place in pixels. */
export type PictureWord = {
  text: string;
  left: number;
  right: number;
  top: number;
  bottom: number;
  /** Two readings of it did not agree. */
  unsure?: boolean;
};

export type FoundHolding = {
  symbol: string;
  name: string;
  quantity: number | null;
  valueCents: number | null;
  costCents: number | null;
  /** Null when the picture has a currency for it that we could not read. */
  currency: Currency | null;
  /** One of its numbers may be misread. */
  unsure: boolean;
};

export type FoundPortfolio = {
  holdings: FoundHolding[];
  hasUsd: boolean;
  /** Canadian dollars for one US dollar, when the shares of the whole give it away. */
  usdRate: number | null;
};

type Line = PictureWord[];
type Column =
  "name" | "currency" | "quantity" | "value" | "cost" | "averageCost" | "price" | "share" | "other";
type Header = { column: Column; middle: number };
type Table = { headers: Header[]; rows: Line[] };

const TICKER = /^[A-Z]{1,5}(?:[.-](?:TO|V|NE|CN|UN|U|B|A|PR[.-]?[A-Z]|TO|X))*$/;
/** Capital words that sit where a ticker would, but are not one. */
const NOT_TICKERS = new Set(
  (
    "ETF USD CAD TFSA RRSP FHSA RESP LIRA RRIF CASH NAV ALL TODAY DAY DAYS TOTAL VALUE PRICE COST BOOK MARKET " +
    "AVG QTY SHARES UNITS SYMBOL NAME BUY SELL HOLD HOME TRADE PM AM LTE WIFI GAIN LOSS P&L PL OPEN YTD MAX " +
    "STOCKS CRYPTO BONDS FUNDS INC CORP LTD THE AND OF INDEX WEEK MONTH YEAR W M Y D"
  ).split(" "),
);
const SHARES = /^(shares?|units?|shs?|qty)\b/i;
const AMOUNT = /^([+\-−–(]?)\$?\(?([\d,]+(?:\.\d+)?)\)?$/;

const middleOf = (word: PictureWord) => (word.left + word.right) / 2;

/** Puts words that sit at the same height on one line, whatever block they were found in. */
export function toRows(words: PictureWord[]): Line[] {
  const lines: Line[] = [];
  for (const word of words.toSorted((a, b) => a.top + a.bottom - b.top - b.bottom)) {
    const line = lines.at(-1);
    const middle = (word.top + word.bottom) / 2;
    if (line?.some(({ top, bottom }) => middle > top && middle < bottom)) line.push(word);
    else lines.push([word]);
  }
  return lines.map((line) => line.toSorted((a, b) => a.left - b.left));
}

function readNumber(text: string): number | null {
  const match = AMOUNT.exec(text.replace(/[*|%]/g, ""));
  if (!match) return null;
  const value = Number(match[2]!.replaceAll(",", ""));
  return Number.isFinite(value) ? value : null;
}

const isMoney = (text: string) => /^\$[\d,]+(\.\d+)?$/.test(text) || /^[\d,]+\.\d{2}$/.test(text);
const isSigned = (text: string) => /^[+\-−–(▲▼]/.test(text);

function readTicker(text: string, except = NOT_TICKERS): string | null {
  const word = text.replace(/[^A-Za-z.-]/g, "").replace(/[.-]+$/, "");
  return word.length > 1 && TICKER.test(word) && !except.has(word) ? word : null;
}

/** The ticker a line opens with. A logo before it is often read as a stray letter or two. */
function tickerOf(line: Line): { symbol: string; rest: Line } | null {
  for (const [index, word] of line.slice(0, 3).entries()) {
    const symbol = readTicker(word.text);
    if (symbol) return { symbol, rest: line.slice(index + 1) };
    if (word.text.length > 2) return null;
  }
  return null;
}

const HEADINGS: [RegExp, Column][] = [
  [/^(average|avg\.?|unit) (cost|price|book)/i, "averageCost"],
  [/^(quantity|qty|shares|units|holdings?)$/i, "quantity"],
  [/^(book|total cost|cost)/i, "cost"],
  [/^(market value|mkt\.? val|total value|value|market)/i, "value"],
  [/^(last|price|current price)/i, "price"],
  [/^(allocation|weight|% of)/i, "share"],
  [/^currency/i, "currency"],
  [/^(symbol|ticker|name|security|investment|position|description)/i, "name"],
  [/^(open|today|day|total|gain|p&l|p\/l|return|change|%|all$|unrealized)/i, "other"],
];

/** Column titles, if this line is the top of a table. Words close together are one title. */
function headersOf(line: Line): Header[] | null {
  const titles: Line[] = [];
  for (const word of line) {
    const before = titles.at(-1)?.at(-1);
    const gap = before ? word.left - before.right : Infinity;
    if (gap < (word.bottom - word.top) * 0.9) titles.at(-1)!.push(word);
    else titles.push([word]);
  }
  const headers = titles.flatMap((title, place): Header[] => {
    const text = title.map((word) => word.text).join(" ");
    const known = HEADINGS.find(([pattern]) => pattern.test(text))?.[1];
    // "Holdings" over the first column is about what they are, not how many.
    const column = place === 0 && known === "quantity" && /^hold/i.test(text) ? "name" : known;
    return column ? [{ column, middle: (title[0]!.left + title.at(-1)!.right) / 2 }] : [];
  });
  const has = (column: Column) => headers.some((header) => header.column === column);
  return headers.length > 1 && has("value") ? headers : null;
}

const cents = (value: number | null | undefined) =>
  value == null ? null : Math.round(value * 100);

function nearestHeader(word: PictureWord, headers: Header[]): Header {
  const distance = (header: Header) => Math.abs(header.middle - middleOf(word));
  return headers.reduce((best, header) => (distance(header) < distance(best) ? header : best));
}

const isUsd = (text: string) => /^(U?USD|US\$)/i.test(text);

/** Under a heading that says currency, the first letter is enough. "USD" can be read as "usb". */
function readCurrency(text: string): Currency | null {
  if (/^U/i.test(text)) return "USD";
  return /^[CG]/i.test(text) ? "CAD" : null;
}

/** Tickers sit under each other. This is the word at that spot in each row, or undefined. */
function tickerColumn({ headers, rows }: Table): (PictureWord | undefined)[] {
  const looksRight = (word: PictureWord) =>
    /^[a-z]{2,5}([.-][a-z]{1,3})*$/i.test(word.text) &&
    !NOT_TICKERS.has(word.text.toUpperCase()) &&
    nearestHeader(word, headers).column !== "currency";
  const isAt = (left: number) => (word: PictureWord) =>
    Math.abs(word.left - left) < Math.max(12, (word.bottom - word.top) * 0.6);
  let best = { left: 0, count: 0 };
  for (const { left } of rows.flat().filter(looksRight)) {
    const isHere = isAt(left);
    const count = rows.filter((row) => row.some((word) => isHere(word) && looksRight(word))).length;
    // Company names come after the ticker, so the first column wins a tie.
    if (count > best.count || (count === best.count && left < best.left)) best = { left, count };
  }
  if (best.count === 0) return rows.map(() => undefined);
  const isHere = isAt(best.left);
  return rows.map((row) => row.find((word) => isHere(word) && /[a-z]/i.test(word.text)));
}

function findTables(words: PictureWord[]): Table[] {
  const tables: Table[] = [];
  for (const line of toRows(words.filter(({ text }) => text.trim()))) {
    const headers = headersOf(line);
    if (headers) tables.push({ headers, rows: [] });
    else tables.at(-1)?.rows.push(line);
  }
  return tables;
}

/** The words in a table that should be tickers, so they can be read again more carefully. */
export function tickerWords(words: PictureWord[]): PictureWord[] {
  return findTables(words).flatMap((table) =>
    tickerColumn(table).filter((word) => word !== undefined),
  );
}

const NUMBERS: Column[] = ["quantity", "value", "cost", "averageCost"];

/** The numbers in a table that end up in the holdings, so they can be read a second time. */
export function numberWords(words: PictureWord[]): PictureWord[] {
  return findTables(words).flatMap(({ headers, rows }) =>
    rows
      .flat()
      .filter(
        (word) =>
          readNumber(word.text) !== null && NUMBERS.includes(nearestHeader(word, headers).column),
      ),
  );
}

/**
 * Places in a table where a number should be, but none was read. A lone "4" is easily missed. Each
 * comes back as an empty word as wide as its column, so that spot can be read on its own.
 */
export function emptyCells(words: PictureWord[]): PictureWord[] {
  return findTables(words).flatMap((table) => {
    const { headers, rows } = table;
    const tickers = tickerColumn(table);
    return headers.flatMap((header) => {
      if (!NUMBERS.includes(header.column)) return [];
      const read = rows.map((row) =>
        row.find(
          (word) => readNumber(word.text) !== null && nearestHeader(word, headers) === header,
        ),
      );
      const column = read.filter((word) => word !== undefined);
      if (column.length === 0) return [];
      const left = Math.min(...column.map((word) => word.left));
      const right = Math.max(...column.map((word) => word.right));
      return rows.flatMap((row, place): PictureWord[] => {
        if (read[place] || !tickers[place]) return [];
        const { top, bottom } = tickers[place];
        return [{ text: "", left, right, top, bottom }];
      });
    });
  });
}

export const sameNumber = (a: string, b: string) => readNumber(a) === readNumber(b);

type Row = { holding: FoundHolding; share: number | null };

function readTable(table: Table): Row[] {
  const tickers = tickerColumn(table);
  return table.rows.flatMap((row, place): Row[] => {
    const word = tickers[place];
    // COST and ALL are real tickers, and here the place says that they are not headings.
    // An "I" is easily read as "!" or "1".
    const letters = word?.text.toUpperCase().replace(/[!1]/g, "I");
    const inPlace = word && readTicker(letters!, new Set(["TOTAL"]));
    const found = inPlace
      ? { symbol: inPlace, rest: row.slice(row.indexOf(word) + 1) }
      : tickerOf(row);
    const read = fromTable(found?.symbol ?? "", found?.rest ?? row, table.headers);
    const { quantity, valueCents } = read.holding;
    read.holding.unsure ||= word?.unsure === true;
    // A row with a gap still counts, so the person can fill it in. A total has no share count.
    const isHolding = found ? quantity !== null || valueCents : quantity !== null && valueCents;
    return isHolding ? [read] : [];
  });
}

/**
 * Some brokers show US holdings in US dollars, but their share of the whole in Canadian. When both
 * kinds are in the picture, only one exchange rate makes the shares come out right.
 */
function rateFrom(rows: Row[]): number | null {
  const total = { CAD: { cents: 0, share: 0 }, USD: { cents: 0, share: 0 } };
  for (const { holding, share } of rows) {
    if (!holding.currency || !holding.valueCents || share === null) return null;
    total[holding.currency].cents += holding.valueCents;
    total[holding.currency].share += share;
  }
  const { CAD, USD } = total;
  if (Math.abs(CAD.share + USD.share - 100) > 0.5 || CAD.share < 2 || USD.share < 2) return null;
  const rate = (USD.share / CAD.share) * (CAD.cents / USD.cents);
  return rate > 1 && rate < 2 ? Math.round(rate * 1000) / 1000 : null;
}

function fromTable(symbol: string, rest: Line, headers: Header[]): Row {
  const found: Partial<Record<Column, number>> = {};
  const name: string[] = [];
  const hasCurrency = headers.some(({ column }) => column === "currency");
  let currency: Currency | null = hasCurrency ? null : "CAD";
  let unsure = false;
  for (const word of rest) {
    const nearest = nearestHeader(word, headers);
    const value = readNumber(word.text);
    if (value === null && nearest.column === "currency" && readCurrency(word.text)) {
      currency = readCurrency(word.text);
      continue;
    }
    if (isUsd(word.text)) {
      currency = "USD";
      continue;
    }
    if (value === null) {
      const isName = symbol && /^[A-Za-z&]/.test(word.text) && !/^CAD$/i.test(word.text);
      if (isName && Object.keys(found).length === 0) name.push(word.text);
      continue;
    }
    found[nearest.column] ??= value;
    unsure ||= word.unsure === true;
  }
  const { quantity = null, averageCost } = found;
  const cost = found.cost ?? (quantity && averageCost ? quantity * averageCost : null);
  const holding = {
    symbol,
    name: name.join(" ").slice(0, 60),
    quantity,
    valueCents: cents(found.value),
    costCents: cents(cost),
    currency,
    unsure,
  };
  return { holding, share: found.share ?? null };
}

/** A phone app shows each holding as a few lines: a ticker, a name, shares and what it is worth. */
function fromBlock(symbol: string, lines: Line[]): FoundHolding {
  let quantity: number | null = null;
  let value: number | null = null;
  let cost: number | null = null;
  let currency: Currency = "CAD";
  const name: string[] = [];
  for (const line of lines) {
    const words = line.map(({ text }) => text);
    const isCost = /\b(book|cost)\b/i.test(words.join(" "));
    words.forEach((text, index) => {
      const number = readNumber(text);
      if (number === null) return;
      const next = words[index + 1] ?? "";
      if (SHARES.test(next) || /^(shares?|units?|qty|quantity):?$/i.test(words[index - 1] ?? "")) {
        if (!text.includes("$")) quantity ??= number;
      } else if (isMoney(text) && !isSigned(text) && !isSigned(words[index - 1] ?? "")) {
        if (isCost) cost ??= number;
        else if (value === null) {
          value = number;
          if (isUsd(next)) currency = "USD";
        }
      }
    });
    if (name.length === 0) {
      const letters = words.filter((text) => /^[A-Za-z&][\w&.'-]*$/.test(text));
      const isLabel = letters.some(
        (text) => SHARES.test(text) || /^(book|cost|avg|cad|usd)$/i.test(text),
      );
      if (letters.length > 0 && !isLabel) name.push(...letters);
    }
  }
  return {
    symbol,
    name: name.join(" ").slice(0, 60),
    quantity,
    valueCents: cents(value),
    costCents: cents(cost),
    currency,
    unsure: false,
  };
}

/** Finds the holdings in a picture of a broker's app or website. The person checks them after. */
export function parsePortfolio(words: PictureWord[]): FoundPortfolio {
  const rows = findTables(words).flatMap(readTable);
  const hasUsd =
    words.some(({ text }) => /\bU?USD?\b|US\$/.test(text)) ||
    rows.some(({ holding }) => holding.currency === "USD");
  if (rows.length > 0) {
    return { holdings: once(rows.map(({ holding }) => holding)), hasUsd, usdRate: rateFrom(rows) };
  }
  const holdings: FoundHolding[] = [];
  let open: { symbol: string; lines: Line[] } | undefined;
  const finish = () => {
    if (open) holdings.push(fromBlock(open.symbol, open.lines));
    open = undefined;
  };
  for (const line of toRows(words.filter(({ text }) => text.trim()))) {
    const found = tickerOf(line);
    if (found) {
      finish();
      open = { symbol: found.symbol, lines: [found.rest] };
    } else if (open && open.lines.length < 5) {
      open.lines.push(line);
    }
  }
  finish();
  // Without a value it was a heading or a stray word, not a holding.
  return { holdings: once(holdings.filter(({ valueCents }) => valueCents)), hasUsd, usdRate: null };
}

function once(holdings: FoundHolding[]): FoundHolding[] {
  return holdings.filter(
    ({ symbol }, place) =>
      !symbol || holdings.findIndex((other) => other.symbol === symbol) === place,
  );
}

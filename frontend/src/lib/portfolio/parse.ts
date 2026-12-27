/** A word found in a picture, with its place in pixels. */
export type PictureWord = {
  text: string;
  left: number;
  right: number;
  top: number;
  bottom: number;
};

export type FoundHolding = {
  symbol: string;
  name: string;
  quantity: number | null;
  valueCents: number | null;
  costCents: number | null;
};

export type FoundPortfolio = {
  holdings: FoundHolding[];
  /** The picture shows amounts in US dollars, which we cannot convert. */
  hasUsd: boolean;
};

type Line = PictureWord[];
type Column = "quantity" | "value" | "cost" | "averageCost" | "price" | "other";
type Header = { column: Column; middle: number };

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
  const match = AMOUNT.exec(text.replace(/[*|]/g, ""));
  if (!match) return null;
  const value = Number(match[2]!.replaceAll(",", ""));
  return Number.isFinite(value) ? value : null;
}

const isMoney = (text: string) => /^\$[\d,]+(\.\d+)?$/.test(text) || /^[\d,]+\.\d{2}$/.test(text);
const isSigned = (text: string) => /^[+\-−–(▲▼]/.test(text);

function readTicker(text: string): string | null {
  const word = text.replace(/[^A-Za-z.-]/g, "").replace(/[.-]+$/, "");
  return word.length > 1 && TICKER.test(word) && !NOT_TICKERS.has(word) ? word : null;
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
  [
    /^(open|today|day|total|gain|p&l|p\/l|return|change|%|all|unrealized|currency|weight|name|symbol)/i,
    "other",
  ],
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
  const headers = titles.flatMap((title): Header[] => {
    const text = title.map((word) => word.text).join(" ");
    const column = HEADINGS.find(([pattern]) => pattern.test(text))?.[1];
    return column ? [{ column, middle: (title[0]!.left + title.at(-1)!.right) / 2 }] : [];
  });
  const has = (column: Column) => headers.some((header) => header.column === column);
  return headers.length > 1 && has("value") ? headers : null;
}

const cents = (value: number | null | undefined) =>
  value == null ? null : Math.round(value * 100);

function fromTable(symbol: string, rest: Line, headers: Header[]): FoundHolding {
  const found: Partial<Record<Column, number>> = {};
  const name: string[] = [];
  for (const word of rest) {
    const value = readNumber(word.text);
    if (value === null) {
      if (/^[A-Za-z&]/.test(word.text) && Object.keys(found).length === 0) name.push(word.text);
      continue;
    }
    const nearest = headers.reduce((best, header) =>
      Math.abs(header.middle - middleOf(word)) < Math.abs(best.middle - middleOf(word))
        ? header
        : best,
    );
    found[nearest.column] ??= value;
  }
  const { quantity = null, averageCost } = found;
  const cost = found.cost ?? (quantity && averageCost ? quantity * averageCost : null);
  return {
    symbol,
    name: name.join(" "),
    quantity,
    valueCents: cents(found.value),
    costCents: cents(cost),
  };
}

/** A phone app shows each holding as a few lines: a ticker, a name, shares and what it is worth. */
function fromBlock(symbol: string, lines: Line[]): FoundHolding {
  let quantity: number | null = null;
  let value: number | null = null;
  let cost: number | null = null;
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
        else value ??= number;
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
  };
}

/** Finds the holdings in a picture of a broker's app or website. The person checks them after. */
export function parsePortfolio(words: PictureWord[]): FoundPortfolio {
  const lines = toRows(words.filter(({ text }) => text.trim()));
  const holdings: FoundHolding[] = [];
  let headers: Header[] | null = null;
  let open: { symbol: string; lines: Line[] } | undefined;
  const finish = () => {
    if (open) holdings.push(fromBlock(open.symbol, open.lines));
    open = undefined;
  };
  for (const line of lines) {
    const titles = headersOf(line);
    if (titles) {
      finish();
      headers = titles;
      continue;
    }
    const found = tickerOf(line);
    if (headers) {
      if (found) holdings.push(fromTable(found.symbol, found.rest, headers));
    } else if (found) {
      finish();
      open = { symbol: found.symbol, lines: [found.rest] };
    } else if (open && open.lines.length < 5) {
      open.lines.push(line);
    }
  }
  finish();
  const seen = new Set<string>();
  return {
    // Without a value it was a heading or a stray word, not a holding.
    holdings: holdings.filter(({ symbol, valueCents }) => {
      if (!valueCents || seen.has(symbol)) return false;
      seen.add(symbol);
      return true;
    }),
    hasUsd: words.some(({ text }) => /\bUSD?\b|US\$/.test(text)),
  };
}

import { describe, expect, it } from "vitest";
import { emptyCells, parsePortfolio, type PictureWord, sameNumber } from "./parse";

/** Lays text out as a picture would have it: ten pixels a letter, thirty a line. */
function picture(...lines: string[]): PictureWord[] {
  return lines.flatMap((line, row) =>
    [...line.matchAll(/\S+/g)].map((match) => ({
      text: match[0],
      left: match.index * 10,
      right: (match.index + match[0].length) * 10,
      top: row * 30,
      bottom: row * 30 + 20,
    })),
  );
}

describe("parsePortfolio", () => {
  it("reads a phone list, where each holding takes a few lines", () => {
    const { holdings, hasUsd } = parsePortfolio(
      picture(
        "9:41                         LTE",
        "TFSA                         $21,000.50",
        "XEQT                         $12,345.67",
        "iShares Core Equity          +$1,234.56",
        "350.25 shares                (11.1%)",
        "e SHOP                       $1,500.00",
        "Shopify                      -$20.00",
        "10 shares",
      ),
    );
    expect(hasUsd).toBe(false);
    expect(holdings).toEqual([
      {
        symbol: "XEQT",
        name: "iShares Core Equity",
        quantity: 350.25,
        valueCents: 1234567,
        costCents: null,
        currency: "CAD",
        unsure: false,
      },
      {
        symbol: "SHOP",
        name: "Shopify",
        quantity: 10,
        valueCents: 150000,
        costCents: null,
        currency: "CAD",
        unsure: false,
      },
    ]);
  });

  it("reads a website table by its headings", () => {
    const { holdings } = parsePortfolio(
      picture(
        "Symbol     Qty      Avg price    Price     Market value    Open P&L",
        "VFV.TO     40       100.00       150.00    6,000.00        2,000.00",
        "BNS        12.5     60.10        70.00     875.00          123.75",
      ),
    );
    expect(holdings).toMatchObject([
      { symbol: "VFV.TO", quantity: 40, valueCents: 600000, costCents: 400000 },
      { symbol: "BNS", quantity: 12.5, valueCents: 87500, costCents: 75125 },
    ]);
  });

  const TABLE = [
    "Holdings   Currency  Allocation  Quantity  Avg cost  Total value  Today's return",
    "o   AAPL   usb       18.21%      10        $180.25   $2,310.40    -$9.44  0.31%",
    "A   cost   uUsD      29.37%      4         $610.08   $3,725.60    +$3.78  0.09%",
    "MN  GOOG   USD       0.04%       0.025     $150.58   $4.62        -$0.02  0.30%",
    "@   AMD    USD       24.60%      22.4805   $115.56   $3,120.15    -$15.23 0.68%",
    "(-  SOFI   USD       11.20%      150       $8.17     $1,420.35    +$61.07 5.66%",
    "Vv  XIC    CAD       16.58%      61.3527   $35.89    $2,944.93    +$15.76 0.41%",
  ];

  it("reads a table with logos and two currencies, and works out the exchange rate", () => {
    const { holdings, hasUsd, usdRate } = parsePortfolio(picture(...TABLE));
    expect(holdings.map(({ symbol, currency }) => `${symbol} ${currency}`)).toEqual([
      "AAPL USD",
      "COST USD",
      "GOOG USD",
      "AMD USD",
      "SOFI USD",
      "XIC CAD",
    ]);
    expect(holdings[0]).toMatchObject({ quantity: 10, valueCents: 231040, costCents: 180250 });
    expect(hasUsd).toBe(true);
    expect(usdRate).toBeCloseTo(1.4, 2);
  });

  it("keeps a row with a gap, and gives no rate when some holdings are missing", () => {
    const words = picture(...TABLE.slice(0, 4), "Total      100%   $17,760.54");
    const { holdings, usdRate } = parsePortfolio(
      words.filter(({ text }) => text !== "$2,310.40" && text !== "cost"),
    );
    expect(holdings.map(({ symbol, valueCents }) => [symbol, valueCents])).toEqual([
      ["AAPL", null],
      ["", 372560],
      ["GOOG", 462],
    ]);
    expect(usdRate).toBeNull();
  });

  it("finds the spot of a number that was missed, so it can be read again", () => {
    const words = picture(...TABLE).filter(({ text }) => text !== "4");
    const cells = emptyCells(words);
    expect(cells).toHaveLength(1);
    const { holdings } = parsePortfolio([...words, { ...cells[0]!, text: "4", unsure: true }]);
    expect(holdings[1]).toMatchObject({ symbol: "COST", quantity: 4, unsure: true });
    expect(emptyCells(picture(...TABLE))).toEqual([]);
  });

  it("reads an I that looks like another mark", () => {
    const table = TABLE.map((line) => line.replace("SOFI", "SOF!"));
    expect(parsePortfolio(picture(...table)).holdings[4]!.symbol).toBe("SOFI");
  });

  it("points out a holding with a number that was read two ways", () => {
    const words = picture(...TABLE).map((word) =>
      word.text === "$4.62" ? { ...word, unsure: true } : word,
    );
    const unsure = parsePortfolio(words).holdings.filter((holding) => holding.unsure);
    expect(unsure.map(({ symbol }) => symbol)).toEqual(["GOOG"]);
    expect(sameNumber("$1,139.88", "1139.88")).toBe(true);
    expect(sameNumber("$5.12", "$6.12")).toBe(false);
  });

  it("notices US dollars and ignores pictures without holdings", () => {
    expect(parsePortfolio(picture("AAPL     $250.00 USD")).hasUsd).toBe(true);
    expect(parsePortfolio(picture("Hello there", "TOTAL $5.00")).holdings).toEqual([]);
  });
});

import { describe, expect, it } from "vitest";
import { parsePortfolio, type PictureWord } from "./parse";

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
      },
      { symbol: "SHOP", name: "Shopify", quantity: 10, valueCents: 150000, costCents: null },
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

  it("notices US dollars and ignores pictures without holdings", () => {
    expect(parsePortfolio(picture("AAPL     $250.00 USD")).hasUsd).toBe(true);
    expect(parsePortfolio(picture("Hello there", "TOTAL $5.00")).holdings).toEqual([]);
  });
});

import { describe, expect, it } from "vitest";
import { readCents } from "./amounts";
import { dateAt, resolveDate, statementEnd } from "./dates";
import type { Word } from "./page-text";
import { readStatement, toCsv } from "./statement";

const TODAY = "2026-12-25";

/** Draws a page from plain text, one letter to every five points. */
function page(text: string): Word[] {
  return text.split("\n").flatMap((line, row) =>
    [...line.matchAll(/\S+/g)].map((match) => ({
      text: match[0],
      left: match.index * 5,
      right: (match.index + match[0].length) * 5,
      bottom: 800 - row * 13,
      size: 11,
    })),
  );
}

const csv = (...pages: string[]) => toCsv(readStatement(pages.map(page), TODAY)).split("\n");

describe("bank account statements", () => {
  it("fills in the date a bank prints once a day, and joins text above the amount", () => {
    const text = `
Your account statement          From December 5, 2025 to January 5, 2026
Your opening balance on December 5, 2025                                      $1,000.00

Date     Description                       Withdrawals ($)   Deposits ($)   Balance ($)
         Opening Balance                                                       1,000.00
12 Dec   Contactless purchase - 1234
         TIM HORTONS #12                              4.50
         e-Transfer received
         JAMIE                                                     50.00      1,045.50
2 Jan    PAYROLL NORTHSHORE                                     2,000.00      3,045.50
         Closing Balance                                                     $3,045.50`;
    expect(csv(text)).toEqual([
      "Date,Description,Money out,Money in",
      '"2025-12-12","Contactless purchase - 1234 TIM HORTONS #12",4.50,',
      '"2025-12-12","e-Transfer received JAMIE",,50.00',
      '"2026-01-02","PAYROLL NORTHSHORE",,2000.00',
    ]);
    expect(readStatement([page(text)], TODAY).balanceCheck).toBe("matches");
  });

  it("reads a date column on the right", () => {
    const text = `
Statement From - To        NOV 28/25 - DEC 31/25
Description                 Withdrawals     Deposits     Date        Balance
STARTING BALANCE                                         NOV28        500.00
LOBLAWS 1042                     60.25                   DEC02        439.75
GC 9134 CANADA                                 120.00    DEC19        559.75`;
    expect(csv(text)).toEqual([
      "Date,Description,Money out,Money in",
      '"2025-12-02","LOBLAWS 1042",60.25,',
      '"2025-12-19","GC 9134 CANADA",,120.00',
    ]);
    expect(readStatement([page(text)], TODAY).balanceCheck).toBe("matches");
  });

  it("joins text below the amount, and headings that wrap", () => {
    const text = `
For the period ending March 31, 2026
                                        Amounts deducted        Amounts added
Date      Description                   from your account ($)   to your account ($)    Balance ($)
Mar 01    Opening balance                                                                 200.00
Mar 04    RETAIL PURCHASE                            20.00                                180.00
          METRO 221
Mar 09    INTEREST                                                         1.00           181.00
Mar 31    Closing totals                             20.00                 1.00

Please tell us about mistakes within 30 days.`;
    expect(csv(text)).toEqual([
      "Date,Description,Money out,Money in",
      '"2026-03-04","RETAIL PURCHASE METRO 221",20.00,',
      '"2026-03-09","INTEREST",,1.00',
    ]);
  });

  it("carries the date over to a new page", () => {
    const heading = "Date      Description         Withdrawals     Deposits     Balance";
    const first = `Statement period to March 31, 2026\n${heading}
Mar 01    Opening balance                                   200.00
Mar 04    METRO 221                 20.00`;
    const second = `${heading}\n          PRESTO                     5.00                   175.00`;
    expect(csv(first, second)[2]).toBe('"2026-03-04","PRESTO",5.00,');
    expect(readStatement([page(first), page(second)], TODAY).balanceCheck).toBe("matches");
  });

  it("notices when the rows do not add up to the printed balance", () => {
    const text = `
Statement period to March 31, 2026
Date      Description         Withdrawals     Deposits     Balance
Mar 01    Opening balance                                   200.00
Mar 04    METRO 221                 20.00                   150.00`;
    expect(readStatement([page(text)], TODAY).balanceCheck).toBe("differs");
  });

  it("reads one signed amount, newest first", () => {
    const text = `
Date          Description          Amount (CAD)     Balance (CAD)
2026-03-09    Pay                     $1,000.00         $1,195.50
2026-03-04    Coffee                    –$4.50           $195.50`;
    expect(csv(text).slice(1)).toEqual([
      '"2026-03-09","Pay",1000.00',
      '"2026-03-04","Coffee",-4.50',
    ]);
    expect(readStatement([page(text)], TODAY).balanceCheck).toBe("matches");
  });
});

describe("card statements", () => {
  it("skips the posting date, the side panel and notes under a row", () => {
    const text = `
STATEMENT FROM FEB 05 TO MAR 04, 2026
Transaction   Posting    Activity description                     Amount ($)      Payment information
Date          Date                                                                Due date  MAR 25, 2026
FEB 06        FEB 07     NETFLIX.COM 866-716-0414                      $18.99     Minimum payment  $10.00
FEB 09        FEB 10     AMAZON.COM SEATTLE                            $27.40     Interest 19.99
                         Foreign currency USD 20.00 rate 1.37
FEB 20        FEB 21     PAYMENT - THANK YOU                         -$500.00
                         Total                                       -$453.61`;
    expect(csv(text)).toEqual([
      "Date,Description,Amount",
      '"2026-02-06","NETFLIX.COM 866-716-0414",18.99',
      '"2026-02-09","AMAZON.COM SEATTLE",27.40',
      '"2026-02-20","PAYMENT - THANK YOU",-500.00',
    ]);
    expect(readStatement([page(text)], TODAY).balanceCheck).toBe("none");
  });

  it("reads row numbers, spending categories, CR and several tables", () => {
    const first = `
Statement date March 14, 2026
Your payments
Trans date   Post date   Description                                      Amount($)
Mar 02       Mar 03      PAYMENT THANK YOU                              300.00 CR
Your new charges and credits
Trans date   Post date   Description                Spend Categories      Amount($)
Feb 27       Mar 01      CINEPLEX "VIP" TORONTO     Restaurants               31.50`;
    const second = `
REF.#   TRANS. DATE   POST DATE   DETAILS                               AMOUNT($)
003     Mar 5         Mar 6       SHELL C12345                              45.00
004     Mar 6         Mar 7       SHELL REFUND                              45.00-`;
    expect(csv(first, second).slice(1)).toEqual([
      '"2026-03-02","PAYMENT THANK YOU",-300.00',
      '"2026-02-27","CINEPLEX ""VIP"" TORONTO",31.50',
      '"2026-03-05","SHELL C12345",45.00',
      '"2026-03-06","SHELL REFUND",-45.00',
    ]);
  });

  it("works without any headings", () => {
    const text = `
Statement closing Mar 14, 2026
Mar 2  Mar 3   ESSO CIRCLE K        52.10
Mar 5  Mar 6   PRESTO               20.00`;
    expect(csv(text).slice(1)).toEqual([
      '"2026-03-02","ESSO CIRCLE K",52.10',
      '"2026-03-05","PRESTO",20.00',
    ]);
  });
});

describe("the balance a statement ends on", () => {
  const closing = (text: string) => readStatement([page(text)], TODAY).closing;
  const card = (total: string) => `Statement period Feb 5, 2026 to Mar 4, 2026
Previous balance            $100.00
Date      Description                         Amount ($)
Feb 10    METRO 221                                20.00
Feb 11    PAYMENT THANK YOU                       -60.00
New balance                 ${total}`;

  it("is used when a card's rows explain it", () => {
    expect(closing(card("$60.00"))).toEqual({ cents: 6000, date: "2026-02-11" });
    expect(readStatement([page(card("$60.00"))], TODAY).balanceCheck).toBe("matches");
  });

  it("is left alone when they do not", () => {
    expect(closing(card("$75.00"))).toBeNull();
    expect(readStatement([page(card("$75.00"))], TODAY).balanceCheck).toBe("none");
  });

  it("comes after the newest row of a bank account", () => {
    const newestFirst = `
Date          Description          Amount (CAD)     Balance (CAD)
2026-03-09    Pay                     $1,000.00         $1,195.50
2026-03-04    Coffee                    –$4.50           $195.50`;
    expect(closing(newestFirst)).toEqual({ cents: 119550, date: "2026-03-09" });
    const bank = (last: string) => `Statement period to March 31, 2026
Date      Description         Withdrawals     Deposits     Balance
Mar 01    Opening balance                                   200.00
Mar 04    METRO 221                 20.00                   180.00
Mar 05    PRESTO                     5.00                   ${last}`;
    expect(closing(bank("175.00"))).toEqual({ cents: 17500, date: "2026-03-05" });
    expect(closing(bank("170.00"))).toBeNull();
  });
});

describe("lines that are easy to get wrong", () => {
  const card = (rows: string) =>
    `Statement period Feb 5, 2026 to Mar 4, 2026
Date      Description                         Amount ($)
${rows}`;

  it("keeps shops named New Balance and Total, but not balance and total lines", () => {
    const text = card(`Feb 10    NEW BALANCE TORONTO                     149.99
Feb 11    TOTAL PET 44                             35.00
Feb 12    TOTAL WINE                               20.00
Mar 4     New balance                             204.99
Mar 4     Total purchases                         204.99
Mar 4     Total                                   204.99`);
    expect(csv(text).slice(1)).toEqual([
      '"2026-02-10","NEW BALANCE TORONTO",149.99',
      '"2026-02-11","TOTAL PET 44",35.00',
      '"2026-02-12","TOTAL WINE",20.00',
    ]);
  });

  it("names the rows it could not read", () => {
    const text = card(`Feb 10    PARKING                                     20
Feb 30    METRO                                    20.00
Feb 12    PRESTO                                   10.00`);
    const statement = readStatement([page(text)], TODAY);
    expect(statement.rows).toHaveLength(1);
    expect(statement.missed).toEqual(["PARKING 20", "METRO"]);
  });

  it("leaves page numbers and page titles out of the descriptions", () => {
    const heading = "Date      Description             Withdrawals     Deposits     Balance";
    const first = `Statement period to March 31, 2026
${heading}
Mar 03    Card purchase
          LOBLAWS                      5.00
Mar 04    Card purchase
          METRO                       20.00                     180.00
          1 of 2`;
    const second = `Your personal banking account statement
From March 1, 2026 to March 31, 2026
Details of your account activity - continued
${heading}
          e-Transfer sent
          SAM                         30.00                     150.00
          2 of 2`;
    expect(csv(first, second).slice(1)).toEqual([
      '"2026-03-03","Card purchase LOBLAWS",5.00,',
      '"2026-03-04","Card purchase METRO",20.00,',
      '"2026-03-04","e-Transfer sent SAM",30.00,',
    ]);
    const below = `Statement period to March 31, 2026
${heading}
Mar 04    METRO                       20.00                     180.00
          Page 1 of 3
          Something else about your account`;
    expect(csv(below)[1]).toBe('"2026-03-04","METRO",20.00,');
  });
});

describe("statements we cannot read", () => {
  it.each([
    ["a scan", "", /picture of a statement/],
    ["no year", "Date  Description  Amount\nMar 4  Coffee please  4.50", /which year/],
    [
      "French",
      "Du 5 mars 2026\nDate  Description  Retraits  Dépôts  Solde\n10 mars METRO 20,00",
      /French/,
    ],
    ["a letter", "Dear customer, on March 4, 2026 we changed our terms.", /could not find a list/],
  ])("explains %s", (_, text, message) => {
    expect(() => readStatement([page(text)], TODAY)).toThrow(message);
  });
});

it("reads the ways banks print dates", () => {
  const read = (text: string) => dateAt(text.split(" "), 0)?.date;
  const fourth = { month: 3, day: 4 };
  expect(read("MAR04")).toEqual({ ...fourth, year: null });
  expect(read("Mar. 4")).toEqual({ ...fourth, year: null });
  expect(read("4 March 2026")).toEqual({ ...fourth, year: 2026 });
  expect(read("2026/03/04")).toEqual({ ...fourth, year: 2026 });
  expect(read("03/04/2026")).toEqual({ asPrinted: "03/04/2026" });
  expect(read("Market 12")).toBeUndefined();
});

it("never dates a row long after the statement ends", () => {
  expect(statementEnd(["Statement date Jan 5, 2026", "Offer ends Jan 9, 2099"], TODAY)).toBe(
    "2026-01-05",
  );
  const on = (month: number, day: number) => resolveDate({ month, day, year: null }, "2026-01-05");
  // A few days late is still this statement. Any later must be the year before.
  expect([on(1, 5), on(1, 8), on(1, 20), on(12, 31)]).toEqual([
    "2026-01-05",
    "2026-01-08",
    "2025-01-20",
    "2025-12-31",
  ]);
  expect(resolveDate({ month: 1, day: 2, year: null }, "2025-12-31")).toBe("2026-01-02");
  expect(on(2, 30)).toBeNull();
});

it("reads amounts to the cent", () => {
  expect(readCents("$1,234,567.89")).toBe(123_456_789);
  expect(readCents("(12.05)")).toBe(-1205);
  expect(readCents("−$0.07")).toBe(-7);
  expect([readCents("5.00CR"), readCents("5.00CR", true)]).toEqual([-500, 500]);
  expect([readCents("5.00OD", true), readCents("12"), readCents("1.234")]).toEqual([
    -500,
    null,
    null,
  ]);
});

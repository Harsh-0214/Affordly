import { describe, expect, it } from "vitest";
import type { Schemas } from "./api";
import { fileSignature, guessAccount } from "./guess-account";

function preview(rows: [string, string][], positive_is_spending = false): Schemas["Preview"] {
  return {
    columns: ["Date", "Description", "Amount"],
    sample: rows.map(([what, amount]) => ["2026-04-01", what, amount]),
    row_count: rows.length,
    has_header: true,
    date_column: 0,
    description_column: 1,
    amount_column: 2,
    out_column: null,
    in_column: null,
    positive_is_spending,
    date_formats: [],
  };
}
const SHOPS = preview([["METRO 221", "-4.00"]]);
const guess = (fileName: string, rows = SHOPS, heading = "") =>
  guessAccount({ fileName, heading, preview: rows }, [], {});

describe("guessAccount", () => {
  it("goes by the name of the file", () => {
    expect(guess("TD_Visa_2026-03.csv")).toEqual({
      kind: "credit_card",
      name: "TD Visa",
      sure: true,
    });
    expect(guess("tfsa.csv")).toMatchObject({ kind: "tfsa", name: "TFSA" });
    expect(guess("tangerine savings.csv")).toMatchObject({ name: "Tangerine savings" });
  });

  it("goes by the rows when the name says nothing", () => {
    const card = preview([["PAYMENT - THANK YOU", "-50.00"]]);
    expect(guess("download.csv", card)).toMatchObject({ kind: "credit_card", sure: true });
    const pay = preview([["NORTHSHORE PAYROLL", "2000.00"]]);
    expect(guess("a.csv", pay)).toMatchObject({ kind: "chequing", sure: true });
    const interest = preview([["INTEREST PAID", "1.00"]]);
    expect(guess("a.csv", interest)).toMatchObject({ kind: "savings", sure: true });
  });

  it("says when it is not sure", () => {
    expect(guess("a.csv")).toEqual({ kind: "chequing", name: "Chequing", sure: false });
    expect(guess("a.csv", preview([["METRO", "4.00"]], true))).toMatchObject({
      kind: "credit_card",
      sure: false,
    });
  });

  it("uses an account that is already here", () => {
    const accounts = [
      { id: "1", name: "Everyday", kind: "chequing" as const },
      { id: "2", name: "TD Visa", kind: "credit_card" as const },
      { id: "3", name: "Mastercard", kind: "credit_card" as const },
    ];
    const pick = (fileName: string, remembered = {}) =>
      guessAccount({ fileName, preview: SHOPS }, accounts, remembered).accountId;
    expect(pick("mastercard-april.csv")).toBe("3");
    expect(pick("visa april.csv")).toBe("2");
    expect(pick("chequing.csv")).toBe("1");
    expect(pick("bills april 2026.csv", { bills: "Mastercard" })).toBe("3");
  });
});

describe("fileSignature", () => {
  it("drops dates and words every file has", () => {
    expect(fileSignature("cibc-export_2026-04-30 (2).csv")).toBe("cibc");
    expect(fileSignature("April 2026 statement.pdf")).toBeUndefined();
  });
});

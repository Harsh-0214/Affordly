import { describe, expect, it } from "vitest";
import {
  longDate,
  money,
  moneyInputValue,
  parseMoney,
  parseRate,
  plural,
  rate,
  readable,
  daysInMonth,
} from "./format";

describe("money", () => {
  it.each([
    [0, "$0.00"],
    [5, "$0.05"],
    [-123456, "-$1,234.56"],
    [100000000, "$1,000,000.00"],
  ])("formats %i cents", (cents, text) => expect(money(cents)).toBe(text));

  it("rounds to whole dollars when asked", () => {
    expect(money(123456, { round: true })).toBe("$1,235");
  });
});

describe("parseMoney", () => {
  it.each([
    ["19.99", 1999],
    ["$1,234.5", 123450],
    ["1 200", 120000],
    ["0.29", 29],
    ["7.", 700],
  ])("reads %s", (text, cents) => expect(parseMoney(text)).toBe(cents));

  it.each(["", "abc", "-5", "1.999", "1,23", "1e3", "12.3.4"])("refuses %s", (text) =>
    expect(parseMoney(text)).toBeNull(),
  );

  it("round-trips every amount under $50", () => {
    for (let cents = 0; cents < 5000; cents++) {
      expect(parseMoney(moneyInputValue(cents))).toBe(cents);
    }
  });
});

it("shows calendar dates without shifting them by time zone", () => {
  expect(longDate("2026-03-01")).toBe("March 1, 2026");
});

it("makes text easier to read", () => {
  expect(readable("TIM HORTONS #12")).toBe("Tim Hortons #12");
  expect(readable("FARM BOY TORONTO ON")).toBe("Farm Boy Toronto ON");
  expect(plural(1, "month")).toBe("1 month");
  expect(plural(2, "month")).toBe("2 months");
});

it("rates are read as hundredths of a percent", () => {
  expect(parseRate("4.59")).toBe(459);
  expect(parseRate("4.5 %")).toBe(450);
  expect(parseRate("5")).toBe(500);
  expect(parseRate("4.595")).toBeNull();
  expect(parseRate("abc")).toBeNull();
  expect(rate(405)).toBe("4.05%");
});

it("month lengths include leap years", () => {
  expect(["2026-12", "2026-02", "2028-02", "2026-11"].map(daysInMonth)).toEqual([31, 28, 29, 30]);
});

import { expect, test } from "vitest";
import { evenShare, restOf } from "./split";
import { monthAfter, monthsToCover } from "./what-if";

test("a goal takes whole months, or never comes", () => {
  expect(monthsToCover(100_000, 25_000)).toBe(4);
  expect(monthsToCover(100_001, 25_000)).toBe(5);
  expect(monthsToCover(0, 0)).toBe(0);
  expect(monthsToCover(100, 0)).toBeNull();
  expect(monthsToCover(60_100, 100)).toBeNull();
});

test("months are counted over the end of a year", () => {
  expect(monthAfter("2026-12-28", 0)).toBe("2026-12-01");
  expect(monthAfter("2026-12-28", 1)).toBe("2027-01-01");
  expect(monthAfter("2026-01-31", 23)).toBe("2027-12-01");
});

test("the first part of a split is whatever is left", () => {
  expect(restOf(10_000, [2_500, 500])).toBe(7_000);
  expect(restOf(10_000, [10_000])).toBe(0);
  expect(restOf(10_000, [10_001])).toBe(-1);
  expect(restOf(10_000, [2_500, null])).toBeNull();
  expect(restOf(10_000, [0])).toBeNull();
});

test("an even share leaves the odd cent with the person who paid", () => {
  expect(evenShare(10_001, 1)).toBe(5_000);
  expect(evenShare(10_000, 2)).toBe(3_333);
});

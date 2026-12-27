import { expect, test } from "vitest";
import { nearDate } from "@/lib/format";
import { ticks } from "./scale";

test("ticks are round, start from zero and cover every value", () => {
  expect(ticks([120_000, 449_000])).toEqual([0, 200_000, 400_000, 600_000]);
  expect(ticks([0, 0])).toEqual([0, 100]);
});

test("a balance that hardly moves is not pressed flat against the top", () => {
  const found = ticks([2_050_000, 2_100_000]);
  expect(found[0]).toBeGreaterThan(1_900_000);
  expect(found[0]).toBeLessThanOrEqual(2_050_000);
  expect(found.at(-1)).toBeGreaterThanOrEqual(2_100_000);
});

test("a balance below zero keeps zero in view", () => {
  const found = ticks([-40_000, 90_000]);
  expect(found).toContain(0);
  expect(found[0]).toBeLessThanOrEqual(-40_000);
  expect(ticks([500_000, 500_000]).length).toBeGreaterThan(1);
});

test("the year is left out of a date that is close by", () => {
  expect(nearDate("2026-11-27", "2026-12-27")).toBe("November 27");
  expect(nearDate("2026-11-27", "2027-01-03")).toBe("November 27");
  expect(nearDate("2025-11-27", "2026-12-27")).toBe("November 27, 2025");
});

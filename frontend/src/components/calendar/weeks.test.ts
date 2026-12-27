import { describe, expect, it } from "vitest";
import { nextMonth, weeksOf } from "./weeks";

describe("weeksOf", () => {
  it("starts on a Sunday and holds every day once", () => {
    const weeks = weeksOf("2026-04");
    expect(weeks[0]).toEqual([
      null,
      null,
      null,
      "2026-04-01",
      "2026-04-02",
      "2026-04-03",
      "2026-04-04",
    ]);
    expect(weeks.every((week) => week.length === 7)).toBe(true);
    expect(weeks.flat().filter(Boolean)).toHaveLength(30);
  });

  it("fits a February that starts on a Sunday in four rows", () => {
    expect(weeksOf("2026-02")).toHaveLength(4);
    expect(weeksOf("2028-02").flat()).toContain("2028-02-29");
  });
});

it("knows the month after", () => {
  expect(nextMonth("2026-12")).toBe("2027-01");
  expect(nextMonth("2026-01")).toBe("2026-02");
});

import { describe, expect, it } from "vitest";
import { lastDay } from "./day";

const held = (value: number, change: number | null, day: string | null) => ({
  value_cents: value,
  day_change_cents: change,
  day_change_on: day,
});

describe("how the last trading day went", () => {
  it("adds up what moved, and says which day it was", () => {
    const holdings = [
      held(10_100, 100, "2026-12-24"),
      held(4_950, -50, "2026-12-24"),
      held(900, null, null),
    ];
    expect(lastDay(holdings, "2026-12-24")).toEqual({
      cents: 50,
      before_cents: 15_000,
      when: "today",
    });
    expect(lastDay(holdings, "2026-12-27")?.when).toBe("on Thursday");
  });

  it("is about the day most of the money moved on", () => {
    const holdings = [held(10_000, 200, "2026-12-24"), held(500, -90, "2026-12-27")];
    expect(lastDay(holdings, "2026-12-27")).toMatchObject({ cents: 200, when: "on Thursday" });
  });

  it("says nothing when nothing is followed", () => {
    expect(lastDay([held(900, null, null)])).toBeUndefined();
  });
});

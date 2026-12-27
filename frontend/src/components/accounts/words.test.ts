import { expect, test } from "vitest";
import { balanceWords, monthSummary, trendWords } from "./words";

const progress = (from: string, to: string, change: number) => ({
  points: [
    { day: from, cents: 50_000 },
    { day: to, cents: 50_000 + change },
  ],
  is_line: true,
  change_cents: change,
});

test("a recent change is told as how it is going now", () => {
  const card = progress("2026-01-30", "2026-02-28", -29_000);
  expect(trendWords(card, true, "2026-03-14")).toEqual({
    way: "Down",
    size: "$290",
    rest: "since January 30, nice work",
    good: true,
  });
});

test("an old change gives both dates and no pat on the back", () => {
  const card = progress("2026-01-30", "2026-02-28", -29_000);
  expect(trendWords(card, true, "2026-03-15").rest).toBe("from January 30 to February 28");
  const same = progress("2026-01-30", "2026-02-28", 0);
  expect(trendWords(same, false, "2026-06-01")).toMatchObject({
    way: "No change",
    rest: "from January 30 to February 28",
  });
});

test("a card paid too much is in credit", () => {
  expect(balanceWords(-5_000, true)).toBe("$50.00 in credit");
  expect(balanceWords(5_000, true)).toBe("$50.00 owed");
  expect(balanceWords(-5_000, false)).toBe("-$50.00");
});

test("one month is only called this month when it is", () => {
  const months = [{ month: "2026-02", in_cents: 90_000, out_cents: 10_000 }];
  expect(monthSummary("savings", months, "2026-02-20")).toMatch(/^This month, you put in \$800/);
  expect(monthSummary("savings", months, "2026-04-02")).toMatch(/^In February, you put in/);
  expect(monthSummary("savings", months, "2027-04-02")).toMatch(/^In February 2026, you put in/);
});

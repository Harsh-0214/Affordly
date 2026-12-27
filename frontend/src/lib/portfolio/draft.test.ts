import { describe, expect, it } from "vitest";
import { emptyDraft, mergeHoldings, readDrafts } from "./draft";

const draft = (change: object) => ({ ...emptyDraft(), ...change });
const OLD = [
  { symbol: "XEQT", name: "iShares", quantity: 10, value_cents: 100, cost_cents: 90 },
  { symbol: "VFV", name: "Vanguard", quantity: 1, value_cents: 50, cost_cents: null },
];

describe("readDrafts", () => {
  it("skips empty rows and reads the rest", () => {
    expect(
      readDrafts([draft({}), draft({ symbol: " xeqt ", value: "1,250.40", quantity: "10.5" })]),
    ).toEqual({
      holdings: [
        { symbol: "XEQT", name: "", quantity: "10.5", value_cents: 125040, cost_cents: null },
      ],
    });
  });

  it("says which row is not clear", () => {
    const problem = (...rows: object[]) =>
      (readDrafts(rows.map(draft)) as { problem: string }).problem;
    expect(problem({ symbol: "VFV" })).toContain("what VFV is worth");
    expect(problem({ value: "5" })).toContain("a symbol");
    expect(problem({ symbol: "A", value: "5" }, { symbol: "a", value: "5" })).toContain("twice");
    expect(problem({ symbol: "A", value: "5", quantity: "ten" })).toContain("shares for A");
  });
});

describe("mergeHoldings", () => {
  const next = [{ symbol: "XEQT", name: "", quantity: "10", value_cents: 120, cost_cents: null }];

  it("keeps what a picture does not show", () => {
    expect(mergeHoldings(next, OLD, true)).toEqual([
      { symbol: "XEQT", name: "iShares", quantity: "10", value_cents: 120, cost_cents: 90 },
      OLD[1],
    ]);
    expect(mergeHoldings(next, OLD, false)).toHaveLength(1);
  });

  it("forgets the price paid once the number of shares changes", () => {
    const more = [{ ...next[0]!, quantity: "12" }];
    expect(mergeHoldings(more, OLD, false)[0]!.cost_cents).toBeNull();
  });
});

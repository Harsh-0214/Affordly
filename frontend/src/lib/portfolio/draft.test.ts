import { describe, expect, it } from "vitest";
import { emptyDraft, mergeHoldings, readDrafts, worthAt } from "./draft";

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

  it("turns US dollars into Canadian ones", () => {
    const rows = [
      draft({ symbol: "MSFT", value: "100", cost: "50", currency: "USD" }),
      draft({ symbol: "XIC", value: "10" }),
    ];
    expect(readDrafts(rows, "1.4")).toMatchObject({
      holdings: [
        { value_cents: 14000, cost_cents: 7000 },
        { value_cents: 1000, cost_cents: null },
      ],
    });
    expect(readDrafts(rows, "14")).toHaveProperty("problem");
    expect(readDrafts([draft({ symbol: "A", value: "5", currency: "" })])).toHaveProperty(
      "problem",
    );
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

describe("worthAt", () => {
  it("adds up the shares, or waits", () => {
    expect(worthAt("1,000.5", 4_200)).toBe(4_202_100);
    for (const text of ["", "ten", "0", "-2", "."]) expect(worthAt(text, 4_200)).toBeNull();
  });
});

import { expect, it } from "vitest";
import type { Schemas } from "./api";
import { firstMapping, swapDirection } from "./import";

const preview: Schemas["Preview"] = {
  columns: ["Date", "Description", "Amount"],
  sample: [],
  row_count: 2,
  has_header: true,
  date_column: 0,
  description_column: 1,
  amount_column: 2,
  out_column: null,
  in_column: null,
  positive_is_spending: true,
  date_formats: [{ value: "%Y-%m-%d", label: "2026-03-04" }],
};

it("reads plus as spending on a card, but as money in for a bank account", () => {
  expect(firstMapping(preview, "owed").positive_is_spending).toBe(true);
  expect(firstMapping(preview, "savings").positive_is_spending).toBe(false);
  expect(firstMapping(preview, "everyday").positive_is_spending).toBe(false);
});

it("leaves the date style open when a date can be read two ways", () => {
  const unclear = {
    ...preview,
    date_formats: [...preview.date_formats, { value: "x", label: "x" }],
  };
  expect(firstMapping(preview, "owed").date_format).toBe("%Y-%m-%d");
  expect(firstMapping(unclear, "owed").date_format).toBe("");
});

it("swaps money out and money in, for one amount column or two", () => {
  const single = firstMapping(preview, "owed");
  expect(swapDirection(single).positive_is_spending).toBe(false);
  const split = firstMapping(
    { ...preview, amount_column: null, out_column: 2, in_column: 3 },
    "owed",
  );
  expect(swapDirection(split)).toMatchObject({ out_column: 3, in_column: 2 });
  expect(swapDirection(swapDirection(split))).toEqual(split);
});

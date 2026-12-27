import { expect, it } from "vitest";
import { monthCsv } from "./month-csv";

it("writes one row for each category, in dollars", () => {
  const csv = monthCsv(
    ["2026-01", "2026-02"],
    [
      { name: 'Pets, "all"', cents: [1050, 0] },
      { name: "=SUM(A1)", cents: [5, -100] },
    ],
  );
  expect(csv.split("\r\n")).toEqual([
    "Category,2026-01,2026-02,Total",
    '"Pets, ""all""",10.50,0.00,10.50',
    "'=SUM(A1),0.05,-1.00,-0.95",
  ]);
});

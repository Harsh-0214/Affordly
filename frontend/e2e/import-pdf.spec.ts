import { expect, type Page, test } from "@playwright/test";
import { chooseFiles, expectAccessible, expectNoSidewaysScroll, signUp } from "./helpers";

/** Prints a small statement to a real PDF, the way a bank's website would. */
async function printPdf(page: Page, intro: string, rows: string[][]) {
  const printer = await page.context().newPage();
  const cells = (row: string[]) =>
    row.map((cell, i) => `<td${i > 1 ? ' align="right"' : ""}>${cell}</td>`).join("");
  await printer.setContent(
    `<p>Jamie Example, 12 Sample Street</p><p>Account 00123-4567890</p><p>${intro}</p>
     <table width="100%" cellpadding="4">${rows.map((row) => `<tr>${cells(row)}</tr>`).join("")}</table>`,
  );
  const pdf = await printer.pdf({ format: "Letter" });
  await printer.close();
  return pdf;
}

const BANK_ROWS = [
  ["Date", "Description", "Withdrawals ($)", "Deposits ($)", "Balance ($)"],
  ["Dec 5", "Opening balance", "", "", "500.00"],
  ["Dec 12", "TIM HORTONS #12", "4.50", "", "495.50"],
  ["", "KESTREL &amp; CO", "46.50", "", "449.00"],
  ["Jan 2", "NORTHSHORE PAYROLL", "", "2,000.00", "2,449.00"],
];

test("import a bank statement in PDF", async ({ page }) => {
  await signUp(page);
  const sent: string[] = [];
  page.on("request", (request) => sent.push(request.postData() ?? ""));
  const pdf = await printPdf(page, "Statement period: Dec 5, 2025 to Jan 5, 2026", BANK_ROWS);

  await chooseFiles(page, { name: "statement.pdf", content: pdf });
  await expect(page.getByText("Adds up with the balances")).toBeVisible();
  await page.getByText("Check or change this").click();
  await page.getByText("See the rows").click();
  const table = page.getByRole("region", { name: "Rows in this file" });
  await expect(table.getByRole("row", { name: "2025-12-12 KESTREL & CO $46.50" })).toBeVisible();
  await expect(table.getByRole("row", { name: "2026-01-02 NORTHSHORE PAYROLL" })).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await page.getByRole("button", { name: "Import 1 statement" }).click();
  await expect(page.getByRole("heading", { name: "3 transactions added" })).toBeVisible();
  await expect(page.getByText("Balance set to $2,449.00, as of January 2, 2026.")).toBeVisible();
  expect(sent.join()).toContain("KESTREL");
  expect(sent.join()).not.toMatch(/4567890|Sample Street|%PDF/);

  await page.getByRole("button", { name: "Import more" }).click();
  await chooseFiles(page, { name: "statement.pdf", content: pdf });
  await page.getByRole("button", { name: "Import 1 statement" }).click();
  await expect(page.getByRole("heading", { name: "Nothing new to add" })).toBeVisible();
});

test("a card statement in PDF counts purchases as spending", async ({ page }) => {
  await signUp(page);
  const pdf = await printPdf(page, "Statement date: March 14, 2026", [
    ["Transaction date", "Description", "Amount ($)"],
    ["Mar 2", "METRO 221", "81.20"],
    ["Mar 3", "PRESTO FARE", "20.00"],
    ["Mar 9", "PAYMENT THANK YOU", "-60.00"],
  ]);
  await chooseFiles(page, { name: "card.pdf", content: pdf });
  await expect(page.getByText("No running balance on it")).toBeVisible();
  const cards = page.getByRole("region", { name: "Credit card", exact: true });
  await expect(cards.locator("dl")).toHaveText(
    "Purchases and fees$101.20Payments and refunds$60.00",
  );
});

test("rows that cannot be read are named, and shops called New Balance are kept", async ({
  page,
}) => {
  await signUp(page);
  const pdf = await printPdf(page, "Statement date: March 14, 2026", [
    ["Transaction date", "Description", "Amount ($)"],
    ["Mar 2", "NEW BALANCE TORONTO", "149.99"],
    ["Mar 3", "PRESTO FARE", "20.00"],
    ["Feb 30", "MYSTERY SHOP", "9.00"],
  ]);
  await chooseFiles(page, { name: "card.pdf", content: pdf });
  await expect(page.getByText("We could not read 1 row")).toContainText("MYSTERY SHOP");
  // We are not sure which account it is, so the details are open already.
  await page.getByText("See the rows").click();
  await expect(page.getByRole("row", { name: "NEW BALANCE TORONTO" })).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});

test("a missing month is pointed out, and a search adds up", async ({ page }) => {
  await signUp(page);
  const rows = ["01", "03"].flatMap((month) =>
    Array.from(
      { length: 28 },
      (_, i) => `2026-${month}-${String(i + 1).padStart(2, "0")},SHOP,-1.50`,
    ),
  );
  await chooseFiles(page, {
    name: "a.csv",
    content: Buffer.from(["Date,Description,Amount", ...rows].join("\n")),
  });
  await page.getByRole("button", { name: "Import 1 statement" }).click();
  await page.getByRole("button", { name: "Import more" }).click();
  await expect(page.getByText("You may have missed a statement")).toContainText(
    "January 29, 2026 to February 28, 2026",
  );
  await expectAccessible(page);
  await page.goto("/spending?search=shop");
  await expect(page.getByText("56 transactions: $84.00 out")).toBeVisible();
});

test("a PDF without transactions is refused in plain words", async ({ page }) => {
  await signUp(page);
  const content = await printPdf(page, "Our terms changed on March 4, 2026.", []);
  await chooseFiles(page, { name: "a.pdf", content });
  await expect(page.getByText("could not find a list of transactions")).toBeVisible();
});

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

  await chooseFiles(page, "Chequing", { name: "statement.pdf", content: pdf });
  await expect(page.getByText("Every row adds up")).toBeVisible();
  await page.getByText("See the rows").click();
  const table = page.getByRole("region", { name: "Rows in this file" });
  await expect(table.getByRole("row", { name: "2025-12-12 KESTREL & CO $46.50" })).toBeVisible();
  await expect(table.getByRole("row", { name: "2026-01-02 NORTHSHORE PAYROLL" })).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await page.getByRole("button", { name: "Import 1 statement" }).click();
  await expect(page.getByRole("heading", { name: "3 transactions added" })).toBeVisible();
  expect(sent.join()).toContain("KESTREL");
  expect(sent.join()).not.toMatch(/4567890|Sample Street|%PDF/);

  await page.getByRole("button", { name: "Import more" }).click();
  await chooseFiles(page, "Chequing", { name: "statement.pdf", content: pdf });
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
  await chooseFiles(page, "Credit card", { name: "card.pdf", content: pdf });
  await expect(page.getByText("prints no running balance")).toBeVisible();
  const cards = page.getByRole("region", { name: "Credit cards and loans" });
  await expect(cards.locator("dl")).toHaveText(
    "Purchases and fees$101.20Payments and refunds$60.00",
  );
});

test("a PDF without transactions is refused in plain words", async ({ page }) => {
  await signUp(page);
  const content = await printPdf(page, "Our terms changed on March 4, 2026.", []);
  await chooseFiles(page, "Chequing", { name: "a.pdf", content });
  await expect(page.getByText("could not find a list of transactions")).toBeVisible();
});

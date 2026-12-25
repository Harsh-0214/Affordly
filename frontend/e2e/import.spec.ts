import { expect, test } from "@playwright/test";
import { chooseFile, signUp } from "./helpers";

const STATEMENT = `Date,Description,Amount
03/04/2026,TIM HORTONS #12,-4.50
04/04/2026,KESTREL & CO,-46.50
05/04/2026,NORTHSHORE PAYROLL,2000.00
`;

test("import, skip duplicates and remember a correction", async ({ page }) => {
  await signUp(page);
  await chooseFile(page, STATEMENT);

  const dateStyle = page.getByLabel("Date style");
  await expect(page.getByText("can be read more than one way")).toBeVisible();
  await dateStyle.selectOption({ label: "04/03/2026 (day, month, year)" });
  await page.getByLabel("Account name").fill("Chequing");
  await page.getByRole("button", { name: "Import 3 rows" }).click();
  await expect(page.getByRole("heading", { name: "3 transactions added" })).toBeVisible();

  await page.getByRole("button", { name: "Import another" }).click();
  await chooseFile(page, STATEMENT);
  await dateStyle.selectOption({ label: "04/03/2026 (day, month, year)" });
  await page.getByLabel("Account name").fill("Chequing");
  await page.getByRole("button", { name: "Import 3 rows" }).click();
  await expect(page.getByRole("heading", { name: "Nothing new to add" })).toBeVisible();
  await expect(page.getByText("We skipped 3 transactions")).toBeVisible();

  await page.getByRole("link", { name: "See my overview" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("$51");
  await page.getByRole("link", { name: "Sort them now" }).click();
  await page.getByLabel(/Category for Kestrel/).selectOption({ label: "Shopping" });
  await expect(page.getByText("It now counts as Shopping")).toBeVisible();
  await expect(page.getByText("All sorted")).toBeVisible();
});

test("a file that is not a statement is refused in plain words", async ({ page }) => {
  await signUp(page);
  await chooseFile(page, "hello", "notes.docx");
  await expect(page.getByText("That is not a CSV or PDF file")).toBeVisible();
  await chooseFile(page, "hello", "notes.pdf");
  await expect(page.getByText("We could not open that PDF")).toBeVisible();
  await chooseFile(page, "just one line of text");
  await expect(page.getByText("at least a date, a description and an amount")).toBeVisible();
});

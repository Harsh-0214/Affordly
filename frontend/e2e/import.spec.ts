import { expect, test } from "@playwright/test";
import { chooseFiles, expectAccessible, expectNoSidewaysScroll, signUp } from "./helpers";

const STATEMENT = `Date,Description,Amount
03/04/2026,TIM HORTONS #12,-4.50
04/04/2026,KESTREL & CO,-46.50
05/04/2026,NORTHSHORE PAYROLL,2000.00
`;
const NEXT_STATEMENT = `Date,Description,Amount
03/05/2026,METRO 221,-20.00
`;
const DAY_FIRST = { label: "04/03/2026 (day, month, year)" };

test("import, skip duplicates and remember a correction", async ({ page }) => {
  await signUp(page);
  const add = async () => {
    await chooseFiles(page, "Chequing", { name: "april.csv", content: STATEMENT });
    await expect(page.getByText("can be read more than one way")).toBeVisible();
    await page.getByLabel("Date style").selectOption(DAY_FIRST);
    await page.getByRole("button", { name: "Import 1 statement" }).click();
  };
  await add();
  await expect(page.getByRole("heading", { name: "3 transactions added" })).toBeVisible();

  await page.getByRole("button", { name: "Import more" }).click();
  await add();
  await expect(page.getByRole("heading", { name: "Nothing new to add" })).toBeVisible();
  await expect(page.getByText("3 you already had")).toBeVisible();

  await page.getByRole("link", { name: "See my overview" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("$51");
  await page.getByRole("link", { name: "Sort them now" }).click();
  await page.getByLabel(/Category for Kestrel/).selectOption({ label: "Shopping" });
  await expect(page.getByText("It now counts as Shopping")).toBeVisible();
  await expect(page.getByText("All sorted")).toBeVisible();
});

test("several statements for a bank account, savings and a card go in together", async ({
  page,
}) => {
  await signUp(page);
  await chooseFiles(
    page,
    "Chequing",
    { name: "april.csv", content: STATEMENT },
    { name: "may.csv", content: NEXT_STATEMENT },
  );
  // One answer about dates is enough for every file from that account.
  await expect(page.getByLabel("Date style")).toHaveCount(2);
  await page.getByLabel("Date style").first().selectOption(DAY_FIRST);
  await expect(page.getByLabel("Date style").last()).toHaveValue("%d/%m/%Y");

  await chooseFiles(page, "Savings", {
    name: "tfsa.csv",
    content: "Date,Description,Amount\n2026-04-20,INTEREST PAID,12.00\n",
  });
  await page.getByLabel("Type").first().selectOption("TFSA");
  await chooseFiles(page, "Credit card", {
    name: "visa.csv",
    content:
      "Date,Description,Amount\n2026-04-21,BOOK CITY,30.00\n2026-04-22,METRO 221,40.00\n2026-04-28,PAYMENT THANK YOU,-50.00\n",
  });

  const totals = (name: string) => page.getByRole("region", { name }).locator("dl");
  await expect(totals("Savings")).toHaveText("Taken out$0.00Put in$12.00");
  await expect(totals("Credit cards and loans")).toHaveText(
    "Purchases and fees$70.00Payments and refunds$50.00",
  );
  const card = page.getByRole("region", { name: "Credit cards and loans" });
  await card.getByRole("button", { name: "Swap them" }).click();
  await expect(totals("Credit cards and loans")).toContainText("Purchases and fees$50.00");
  await card.getByRole("button", { name: "Swap them" }).click();
  await expect(totals("Credit cards and loans")).toContainText("Purchases and fees$70.00");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await page.getByRole("button", { name: "Import 4 statements" }).click();
  await expect(page.getByRole("heading", { name: "8 transactions added" })).toBeVisible();
  await expectAccessible(page);

  await page.getByRole("link", { name: "Add my balances" }).click();
  await expect(page.getByRole("region", { name: "Savings" })).toContainText("TFSA");
  await page.goto("/spending");
  await page.getByLabel("Account", { exact: true }).selectOption({ label: "Credit card" });
  await expect(page.getByText("3 transactions")).toBeVisible();
  await expect(page.getByText("-$30.00")).toBeVisible();
});

test("two accounts cannot share a name", async ({ page }) => {
  await signUp(page);
  const content = "Date,Description,Amount\n2026-04-21,BOOK CITY,30.00\n";
  await chooseFiles(page, "Credit card", { name: "visa.csv", content });
  await page.getByRole("button", { name: "Add another card or loan" }).click();
  await chooseFiles(page, "the new account", { name: "other.csv", content });
  const names = page.getByLabel("Account name");
  await names.last().fill("credit card");
  await page.getByRole("button", { name: "Import 2 statements" }).click();
  await expect(page.getByText("Give one a different name")).toBeVisible();
  await names.last().fill("Mastercard");
  await page.getByRole("button", { name: "Import 2 statements" }).click();
  await expect(page.getByRole("heading", { name: "2 transactions added" })).toBeVisible();
});

test("a file that is not a statement is refused, and the others still go in", async ({ page }) => {
  await signUp(page);
  await chooseFiles(
    page,
    "Chequing",
    { name: "notes.docx", content: "hello" },
    { name: "notes.pdf", content: "hello" },
    { name: "line.csv", content: "just one line of text" },
    { name: "good.csv", content: "Date,Description,Amount\n2026-04-21,BOOK CITY,-3.00\n" },
  );
  await expect(page.getByText("That is not a CSV or PDF file")).toBeVisible();
  await expect(page.getByText("We could not open that PDF")).toBeVisible();
  await expect(page.getByText("at least a date, a description and an amount")).toBeVisible();
  await page.getByRole("button", { name: "Import 1 statement" }).click();
  await expect(page.getByRole("heading", { name: "1 transaction added" })).toBeVisible();
  await expect(page.getByText("3 files were not imported")).toBeVisible();
});

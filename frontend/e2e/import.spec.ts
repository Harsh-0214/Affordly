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
    await chooseFiles(page, { name: "april.csv", content: STATEMENT });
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
  await page
    .getByRole("group", { name: /^Category for Kestrel/ })
    .getByRole("button", { name: "Shopping" })
    .click();
  await expect(page.getByText("now counts as Shopping")).toBeVisible();
  await expect(page.getByRole("heading", { name: "All sorted" })).toBeVisible();
});

test("several statements for a bank account, savings and a card go in together", async ({
  page,
}) => {
  await signUp(page);
  await chooseFiles(
    page,
    { name: "april.csv", content: STATEMENT },
    { name: "may.csv", content: NEXT_STATEMENT },
  );
  // One answer about dates is enough for every file from that account.
  await expect(page.getByLabel("Date style")).toHaveCount(2);
  await page.getByLabel("Date style").first().selectOption(DAY_FIRST);
  await expect(page.getByLabel("Date style").last()).toHaveValue("%d/%m/%Y");

  await chooseFiles(page, {
    name: "tfsa.csv",
    content: "Date,Description,Amount\n2026-04-20,INTEREST PAID,12.00\n",
  });
  await chooseFiles(page, {
    name: "visa.csv",
    content:
      "Date,Description,Amount\n2026-04-21,BOOK CITY,30.00\n2026-04-22,METRO 221,40.00\n2026-04-28,PAYMENT THANK YOU,-50.00\n",
  });

  const totals = (name: string) => page.getByRole("region", { name, exact: true }).locator("dl");
  await expect(totals("TFSA")).toHaveText("Taken out$0.00Put in$12.00");
  await expect(totals("Visa")).toHaveText("Purchases and fees$70.00Payments and refunds$50.00");
  const card = page.getByRole("region", { name: "Visa", exact: true });
  await card.getByText("Check or change this").click();
  await card.getByRole("button", { name: "Swap them" }).click();
  await expect(totals("Visa")).toContainText("Purchases and fees$50.00");
  await card.getByRole("button", { name: "Swap them" }).click();
  await expect(totals("Visa")).toContainText("Purchases and fees$70.00");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await page.getByRole("button", { name: "Import 4 statements" }).click();
  await expect(page.getByRole("heading", { name: "8 transactions added" })).toBeVisible();
  await expectAccessible(page);

  const balances = page.getByRole("region", { name: "How much is in each one today?" });
  await balances.getByLabel("TFSA").fill("lots");
  await balances.getByRole("button", { name: "Save balances" }).click();
  await expect(balances.getByLabel("TFSA")).toHaveAccessibleDescription(/Enter an amount such as/);
  await balances.getByLabel("TFSA").fill("1,200");
  await balances.getByLabel("Visa, what you owe").fill("80");
  await balances.getByRole("button", { name: "Save balances" }).click();
  await expect(balances.getByLabel("TFSA")).toHaveCount(0);
  await page.goto("/accounts");
  await expect(page.getByRole("region", { name: "Savings" })).toContainText("$1,200.00");
  await expect(page.getByRole("region", { name: "Credit cards and loans" })).toContainText(
    "$80.00 owed",
  );
  await page.goto("/spending");
  await page.getByLabel("Account", { exact: true }).selectOption({ label: "Visa" });
  await expect(page.getByText("3 transactions")).toBeVisible();
  await expect(page.getByText("-$30.00")).toBeVisible();
});

test("two accounts cannot share a name", async ({ page }) => {
  await signUp(page);
  const content = "Date,Description,Amount\n2026-04-21,BOOK CITY,30.00\n";
  await chooseFiles(page, { name: "visa.csv", content });
  await chooseFiles(page, { name: "mastercard.csv", content });
  const names = page.getByLabel("Account name");
  await expect(names).toHaveCount(2);
  await names.last().fill("visa");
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

test("files go to the right account on their own, and can be moved", async ({ page }) => {
  await signUp(page);
  await chooseFiles(
    page,
    {
      name: "a.csv",
      content: "Date,Description,Amount\n2026-04-21,NORTHSHORE PAYROLL,900.00\n",
    },
    { name: "td visa.csv", content: "Date,Description,Amount\n2026-04-21,BOOK CITY,30.00\n" },
    { name: "b.csv", content: "Date,Description,Amount\n2026-04-23,BOOK CITY,-5.00\n" },
  );
  await expect(page.getByRole("region", { name: "TD Visa" })).toContainText("td visa.csv");
  await expect(page.getByText("This is our best guess")).toHaveCount(1);
  await page.getByLabel("Goes into for b.csv").selectOption({ label: "New: Savings" });
  await expect(page.getByRole("region", { name: "Savings", exact: true })).toContainText("b.csv");
  await expect(page.getByText("This is our best guess")).toHaveCount(0);
  await page.getByRole("button", { name: "Import 3 statements" }).click();
  await expect(page.getByRole("heading", { name: "3 transactions added" })).toBeVisible();

  // The next file with such a name goes to the same place without asking.
  await page.getByRole("button", { name: "Import more" }).click();
  await chooseFiles(page, {
    name: "td visa (1).csv",
    content: "Date,Description,Amount\n2026-05-21,BOOK CITY,31.00\n",
  });
  await expect(page.getByRole("region", { name: "TD Visa" })).toContainText("td visa (1).csv");
  await expect(page.getByLabel("Account name")).toHaveCount(0);
});

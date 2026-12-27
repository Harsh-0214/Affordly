import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, signUp, startDemo } from "./helpers";

test("go month by month, then see everything", async ({ page }) => {
  await startDemo(page);
  const title = page.getByRole("heading", { level: 1 });
  await expect(title).toContainText("so far in");
  await page.getByRole("button", { name: "Earlier month" }).click();
  await expect(page).toHaveURL(/month=\d{4}-\d{2}/);
  await expect(title).not.toContainText("so far");
  await page.getByRole("button", { name: "Later month" }).click();
  await expect(title).toContainText("so far in");

  await page.getByRole("button", { name: "Everything" }).click();
  await expect(title).toContainText("since");
  await page
    .getByRole("group", { name: "Money in and out by month" })
    .getByRole("button")
    .first()
    .click();
  await expect(page.getByRole("button", { name: "Earlier month" })).toBeDisabled();

  // The same month is kept on the way to the transactions.
  const month = new URL(page.url()).searchParams.get("month")!;
  await page.getByRole("link", { name: "Transactions" }).filter({ visible: true }).click();
  await expect(page).toHaveURL(`/spending?month=${month}`);
});

test("the month table adds up and opens what is behind a number", async ({ page }) => {
  await startDemo(page);
  await page.goto("/months");
  const table = page.getByRole("table");
  await expect(table.getByRole("rowheader", { name: "Groceries" })).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download for Excel" }).click();
  const csv = await readFile(await (await download).path(), "utf8");
  expect(csv).toContain("Category,20");
  expect(csv).toContain("Money out,");
  await table
    .getByRole("link", { name: /^Groceries,/ })
    .last()
    .click();
  await expect(page).toHaveURL(/spending\?category=groceries&month=/);
});

test("choose what the overview shows and in which order", async ({ page }) => {
  await startDemo(page);
  const headings = page.getByRole("main").getByRole("heading", { level: 2 });
  await expect(headings.first()).toHaveText("Safe to spend");
  await page.getByRole("button", { name: "Customize" }).click();
  const dialog = page.getByRole("dialog", { name: "Customize the overview" });
  await expectAccessible(page);
  await dialog.getByRole("checkbox", { name: "Watch out for" }).uncheck();
  for (let step = 0; step < 7; step++) {
    await dialog.getByRole("button", { name: "Move Goals up" }).click();
  }
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(dialog).toBeHidden();
  await page.reload();
  await expect(headings.first()).toHaveText("Goals");
  await expect(page.getByRole("region", { name: "Watch out for" })).toHaveCount(0);
});

test("type in entries, change one and delete one", async ({ page }) => {
  await signUp(page);
  await page.goto("/accounts");
  await page.getByRole("button", { name: "Add an everyday account" }).click();
  await page.getByLabel("Name").fill("Everyday");
  await page.getByLabel("How much is in it?").fill("2,000");
  await page.getByRole("button", { name: "Add account" }).click();
  await page.goto("/spending");
  await page.getByRole("main").getByRole("button", { name: "Add" }).click();
  const dialog = page.getByRole("dialog", { name: "Add a transaction" });
  await dialog.getByLabel("What was it?").fill("Metro");
  await dialog.getByLabel("Amount").fill("lots");
  await dialog.getByRole("button", { name: "Add and enter another" }).click();
  await expect(dialog.getByText("Enter an amount such as 12.50.")).toBeVisible();
  await dialog.getByLabel("Amount").fill("42.10");
  await dialog.getByRole("button", { name: "Add and enter another" }).click();
  await expect(dialog.getByText("added to Groceries")).toBeVisible();
  await expect(dialog.getByLabel("What was it?")).toHaveValue("");
  await expectAccessible(page);
  await dialog.getByRole("button", { name: "Money in" }).click();
  await dialog.getByLabel("Where did it come from?").fill("Garage sale");
  await dialog.getByLabel("Amount").fill("60");
  await dialog.getByRole("button", { name: "Add", exact: true }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByText("typed by you")).toHaveCount(2);
  await expect(page.getByText("+$60.00")).toBeVisible();

  await page.getByRole("button", { name: /^More for Metro/ }).click();
  await page.getByRole("menuitem", { name: "Edit" }).click();
  await page.getByRole("dialog").getByLabel("Amount").fill("40");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("-$40.00")).toBeVisible();

  await page.getByRole("button", { name: /^More for Garage Sale/ }).click();
  await page.getByRole("menuitem", { name: "Delete" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("Garage Sale is deleted.")).toBeVisible();
  await expect(page.getByText("+$60.00")).toHaveCount(0);
});

const HOLDINGS = [
  ["XEQT", "iShares Core Equity", "350.25 shares", "$12,345.67"],
  ["VFV", "Vanguard S&amp;P 500", "28 shares", "$4,480.00"],
  ["SHOP", "Shopify Inc", "12 shares", "$1,872.30"],
];

for (const look of ["light", "dark"] as const) {
  test(`holdings are read from a ${look} screenshot without sending it`, async ({ page }) => {
    test.slow(); // Reading a picture takes a few seconds.
    await signUp(page);
    const phone = await page.context().newPage();
    await phone.setViewportSize({ width: 390, height: 500 });
    await phone.setContent(
      `<body style="font:16px sans-serif;margin:20px;${look === "dark" ? "background:#111;color:#eee" : ""}">
       <h2>TFSA</h2>${HOLDINGS.map(
         ([symbol, name, shares, value]) =>
           `<div style="display:flex;justify-content:space-between;margin:24px 0">
            <div><b>${symbol}</b><br>${name}<br>${shares}</div><b>${value}</b></div>`,
       ).join("")}</body>`,
    );
    const buffer = await phone.screenshot();
    await phone.close();
    const sent: string[] = [];
    page.on("request", (request) => {
      if (request.method() !== "GET") sent.push(request.postData() ?? "");
    });

    await page
      .getByLabel("Choose files")
      .setInputFiles({ name: "wealthsimple.png", mimeType: "image/png", buffer });
    const review = page.getByRole("region", { name: "Holdings in wealthsimple.png" });
    await expect(review.getByText("We found 3 holdings")).toBeVisible({ timeout: 45_000 });
    await expect(review.getByLabel("Symbol").first()).toHaveValue("XEQT");
    await expect(review.getByLabel("Shares").first()).toHaveValue("350.25");
    await expect(review.getByLabel("Worth now ($)").nth(2)).toHaveValue("1872.30");
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
    await review.getByRole("button", { name: "Save holdings" }).click();
    await expect(page.getByText("3 holdings saved to TFSA.")).toBeVisible();
    expect(sent.join().length).toBeLessThan(2000);

    await page.goto("/investments");
    await expect(page.getByRole("main")).toContainText("$18,697.97");
    await page.getByRole("button", { name: "Edit the holdings in TFSA" }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("You paid ($)").first().fill("10000");
    await expectAccessible(page);
    await dialog.getByRole("button", { name: "Save holdings" }).click();
    await expect(page.getByRole("region", { name: "TFSA" })).toContainText("Up $2,346 (23.5%)");
  });
}

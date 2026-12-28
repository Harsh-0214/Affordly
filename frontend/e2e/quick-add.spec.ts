import { expect, type Page, test } from "@playwright/test";
import { expectAccessible, signUp, startDemo } from "./helpers";

async function open(page: Page, isMobile: boolean) {
  await page
    .getByRole("button", { name: isMobile ? "Add" : "Add a transaction", exact: true })
    .first()
    .click();
  return page.getByRole("dialog");
}

test("tap the amount, tap what it was, done", async ({ page, isMobile }) => {
  await startDemo(page);
  const dialog = await open(page, Boolean(isMobile));
  await expectAccessible(page);
  for (const key of ["1", "2", "Point", "5", "5", "5"]) {
    await dialog.getByRole("button", { name: key, exact: true }).click();
  }
  await expect(dialog.getByLabel("Amount")).toHaveValue("12.55");
  await dialog.getByRole("button", { name: "Erase the last one" }).click();
  await dialog.getByRole("button", { name: "Next" }).click();
  await expect(dialog.getByRole("heading", { name: "What was the $12.50 for?" })).toBeFocused();
  await expectAccessible(page);
  await dialog.getByRole("button", { name: "Groceries" }).click();
  await expect(dialog.getByRole("heading", { name: "$12.50 Groceries" })).toBeVisible();
  await expectAccessible(page);

  await dialog.getByRole("button", { name: "Yesterday" }).click();
  await expect(dialog.getByRole("button", { name: "Yesterday" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await dialog.getByRole("button", { name: "Add another" }).click();
  await dialog.getByRole("button", { name: /^Tim Hortons \$/ }).click();
  await expect(dialog.getByRole("heading", { name: /Tim Hortons$/ })).toBeVisible();
  await dialog.getByRole("button", { name: "Undo" }).click();
  await expect(dialog.getByLabel("Amount")).toHaveValue("");
  await page.keyboard.press("Escape");

  await page.goto("/spending?search=groceries");
  await expect(page.getByText("-$12.50")).toHaveCount(1);
});

test("a typed name is sorted, and money can come in", async ({ page, isMobile }) => {
  await signUp(page);
  await (await open(page, Boolean(isMobile))).getByRole("link", { name: "Go to Accounts" }).click();
  await page.getByRole("button", { name: "Add an everyday account" }).click();
  await page.getByLabel("Name").fill("Everyday");
  await page.getByLabel("How much is in it?").fill("2,000");
  await page.getByRole("button", { name: "Add account" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("$2,000");

  const dialog = await open(page, Boolean(isMobile));
  await dialog.getByLabel("Amount").fill("42.10");
  await page.keyboard.press("Enter");
  await dialog.getByLabel("Or type a name and we sort it").fill("Metro");
  await page.keyboard.press("Enter");
  await expect(dialog.getByRole("heading", { name: "$42.10 Metro" })).toBeVisible();
  await expect(dialog.getByText("Groceries")).toBeVisible();
  await dialog.getByRole("button", { name: "Add another" }).click();
  await dialog.getByRole("button", { name: "Money in" }).click();
  await dialog.getByLabel("Amount").fill("60");
  await dialog.getByRole("button", { name: "Next" }).click();
  await dialog.getByRole("button", { name: "Pay from work" }).click();
  await dialog.getByRole("button", { name: "Done" }).click();
  await page.goto("/spending");
  await expect(page.getByText("+$60.00")).toBeVisible();
});

test("the app can be installed, with a shortcut to adding something", async ({ page }) => {
  await startDemo(page);
  const manifest = await (await page.request.get("/manifest.webmanifest")).json();
  for (const { src } of manifest.icons) {
    expect((await page.request.get(src)).headers()["content-type"]).toBe("image/png");
  }
  await expect(page.locator('link[rel="manifest"]')).toHaveCount(1);
  await expect(page.locator('link[rel="apple-touch-icon"]')).toHaveCount(1);
  await page.goto(manifest.shortcuts[0].url);
  await page.getByRole("dialog", { name: "Add a transaction" }).getByLabel("Close").click();
  await expect(page).toHaveURL("/overview");
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { chooseFiles, expectAccessible, PASSWORD, signUp, startDemo } from "./helpers";

test("the AI helper appears only after it is turned on", async ({ page }) => {
  await startDemo(page);
  await page.goto("/house");
  await expect(page.getByRole("heading", { name: "Cash you need" })).toBeVisible();
  const another = page.getByRole("button", { name: "Explain it another way" });
  await expect(another).toHaveCount(0);

  await page.goto("/settings");
  const saved = page.waitForResponse(
    (r) => r.url().endsWith("/api/me") && r.request().method() === "PATCH",
  );
  await page.getByLabel("Use the AI helper").check();
  await saved;
  await page.goto("/house");
  await another.click();
  await expect(page.getByText("Think of it this way.")).toBeVisible();
  await expect(page.getByText("Worded by AI.")).toBeVisible();

  await page.goto("/afford");
  await page.getByLabel("What do you want to buy?").fill("Bike");
  await page.getByLabel("Price").fill("2600");
  await page.getByRole("button", { name: "Can I afford it?" }).click();
  await another.click();
  await expect(page.getByText("The price of the item is $2,600.00")).toBeVisible();
  await expectAccessible(page);

  await page.goto("/sort");
  await page.getByRole("button", { name: "Sort these with AI" }).click();
  await expect(page.getByText(/The AI helper sorted \d+ purchase/)).toBeVisible();
});

test("download data, change password, then delete the account", async ({ page }) => {
  await signUp(page);
  await page.goto("/settings");

  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download everything (JSON)" }).click();
  const file = await (await download).path();
  expect(JSON.parse(await readFile(file, "utf8")).account.email).toContain("@example.com");

  await page.getByLabel("Current password").fill("not my password");
  await page.getByLabel("New password").fill("a different password");
  await page.getByRole("button", { name: "Change password" }).click();
  await expect(page.getByText("That is not your current password.")).toBeVisible();
  await page.getByLabel("Current password").fill(PASSWORD);
  await page.getByRole("button", { name: "Change password" }).click();
  await expect(page.getByText("Password changed.")).toBeVisible();

  await page.getByRole("button", { name: "Delete account" }).click();
  await page.getByLabel("Your password").fill("a different password");
  await page.getByRole("button", { name: "Delete everything" }).click();
  await expect(page).toHaveURL("/");
  await page.goto("/settings");
  await expect(page).toHaveURL("/login");
});

test("remove an imported account", async ({ page }) => {
  await startDemo(page);
  await page.goto("/accounts");
  await page.getByRole("button", { name: "Edit Visa card" }).click();
  await page.getByRole("button", { name: "Remove Visa card" }).click();
  await expectAccessible(page);
  await page.getByRole("button", { name: "Remove account" }).click();
  await expect(page.getByText("Visa card")).toHaveCount(0);
  await expect(page.getByText("Everyday chequing")).toBeVisible();
});

test("with the AI helper on, an import sorts the shops we do not know", async ({ page }) => {
  await signUp(page);
  await page.goto("/settings");
  const saved = page.waitForResponse(
    (r) => r.url().endsWith("/api/me") && r.request().method() === "PATCH",
  );
  await page.getByLabel("Use the AI helper").check();
  await saved;
  await page.goto("/import");
  await chooseFiles(page, {
    name: "chequing.csv",
    content: "Date,Description,Amount\n2026-04-21,KESTREL & CO,-30.00\n",
  });
  await page.getByRole("button", { name: "Import 1 statement" }).click();
  await expect(page.getByText("Every one of them is sorted")).toBeVisible();
});

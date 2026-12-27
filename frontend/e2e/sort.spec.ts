import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, importCsv, signUp } from "./helpers";

const STATEMENT = `Date,Description,Amount
2026-03-01,PAYDIRECT*KESTREL,-20.00
2026-03-02,PAYDIRECT*LUMEN,-10.00
2026-03-03,PAYDIRECT*OAKEN,-5.00
2026-03-04,KABOB HUT,-14.00
2026-03-05,E-TRANSFER RENT M SINGH,-950.00
`;

test("our guess comes first, and one word sorts many shops except one", async ({ page }) => {
  await signUp(page);
  await importCsv(page, STATEMENT);
  await page.goto("/sort");
  // Rent said so itself.
  await expect(page.getByText("4 shops left")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  const guesses = page.getByRole("group", { name: "Category for Kabob Hut" });
  await expect(guesses.getByRole("button").first()).toHaveText("Eating out?");
  await guesses.getByRole("button", { name: "Eating out?" }).click();
  await expect(page.getByText("3 shops left")).toBeVisible();

  await page.getByRole("button", { name: "Sort every “paydirect”" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Count it as").selectOption("entertainment");
  await dialog.getByLabel(/^Paydirect\*lumen/i).uncheck();
  await dialog.getByRole("button", { name: "Save rule" }).click();
  await expect(page.getByText("Everything that says “paydirect” now counts as Fun")).toBeVisible();
  await expect(page.getByText("1 shop left")).toBeVisible();
});

test("a new goal can start from what a month costs", async ({ page }) => {
  await signUp(page);
  await importCsv(page, STATEMENT);
  await page.goto("/goals");
  const idea = page.getByRole("button", { name: /^Rainy day fund/ });
  await expect(idea).toBeVisible();
  await expectAccessible(page);
  await idea.click();
  await expect(page.getByLabel("What are you saving for?")).toHaveValue("Rainy day fund");
  await expect(page.getByLabel("How much do you need?")).not.toHaveValue("");
  await page.getByRole("button", { name: "Add goal" }).click();
  await expect(page.getByRole("heading", { name: "Rainy day fund" })).toBeVisible();
});

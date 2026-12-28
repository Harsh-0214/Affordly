import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, signUp, startDemo } from "./helpers";

test("keep track of a TFSA, a card and a yearly bill", async ({ page }) => {
  await signUp(page);
  await page.goto("/accounts");
  await page.getByRole("button", { name: "Add an everyday account" }).click();
  await page.getByLabel("Name").fill("Everyday");
  await page.getByLabel("How much is in it?").fill("lots");
  await page.getByRole("button", { name: "Add account" }).click();
  await expect(page.getByText("Enter an amount such as 1,250 or 0.")).toBeVisible();
  await page.getByLabel("How much is in it?").fill("2,000");
  await page.getByRole("button", { name: "Add account" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("You have $2,000");
  // The first form is on its way out, and the next one looks the same.
  await expect(page.getByRole("button", { name: "Add account" })).toHaveCount(0);

  await page.getByRole("button", { name: "Add a savings account" }).click();
  await page.getByLabel("Type of account").selectOption("TFSA");
  await expect(page.getByLabel("I spend from this account")).not.toBeChecked();
  await page.getByLabel("Name").fill("My TFSA");
  await page.getByLabel("How much is in it?").fill("6500");
  await page.getByRole("button", { name: "Add account" }).click();

  await expect(page.getByRole("heading", { name: "My TFSA" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Add account" })).toHaveCount(0);
  await page.getByRole("button", { name: "Add a card or loan" }).click();
  await page.getByLabel("Type of account").selectOption("Credit card");
  await page.getByLabel("Name").fill("Visa");
  await page.getByLabel("How much do you owe?").fill("450.25");
  await expectAccessible(page);
  await page.getByRole("button", { name: "Add account" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("$8,050");

  await page.getByRole("button", { name: "Add a payment" }).click();
  await page.getByLabel("What is it for?").fill("Life insurance");
  await page.getByLabel("How much each time?").fill("500");
  const nextYear = new Date().getFullYear() + 1;
  await page.getByLabel("When is the next one?").fill(`${nextYear}-01-15`);
  await page.getByRole("button", { name: "Add payment" }).click();
  await expect(page.getByText(`Every year, next on January 15, ${nextYear}`)).toBeVisible();
  await expect(page.getByText("Set aside $41.67 a month and these are covered.")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await page.getByRole("button", { name: "Edit Life insurance" }).click();
  await page.getByRole("button", { name: "Remove Life insurance" }).click();
  await page.getByRole("button", { name: "Remove payment" }).click();
  await expect(page.getByText("Life insurance", { exact: true })).toHaveCount(0);
});

test("a bigger card bill changes the answer", async ({ page }) => {
  await startDemo(page);
  const ask = async () => {
    await page.goto("/afford");
    await page.getByLabel("What do you want to buy?").fill("Coffee");
    await page.getByLabel("Price").fill("5");
    await page.getByRole("button", { name: "Can I afford it?" }).click();
    return page.getByRole("region", { name: "Answer" });
  };
  await expect((await ask()).getByText("Yes", { exact: true })).toBeVisible();

  await page.goto("/accounts");
  await page.getByRole("button", { name: "Edit Visa card" }).click();
  await page.getByLabel("How much do you owe?").fill("4,000");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("$4,000.00").first()).toBeVisible();

  const answer = await ask();
  await expect(answer.getByText("Yes", { exact: true })).toHaveCount(0);
  await expect(answer).toContainText("$4,000.00 you owe on cards");
});

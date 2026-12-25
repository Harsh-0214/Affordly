import { expect, test } from "@playwright/test";
import { expectAccessible, signUp } from "./helpers";

test("plan a house, see the gap and what closes it, then change the numbers", async ({ page }) => {
  await signUp(page);
  await page.goto("/house");
  await page.getByLabel("Price of the home").fill("500,000");
  await page.getByLabel("Where").selectOption("AB");
  await page.getByLabel("Saved for it so far").fill("20,000");
  await page.getByLabel("Setting aside each month").fill("1,000");
  await page.getByLabel("Household income per year").fill("90,000");
  await page.getByLabel("Mortgage rate (%)").fill("four");
  await page.getByRole("button", { name: "Show my plan" }).click();
  await expect(page.getByText("Enter a rate such as 4.59.")).toBeVisible();
  await expectAccessible(page);

  await page.getByLabel("Mortgage rate (%)").fill("4.5");
  await page.getByRole("button", { name: "Show my plan" }).click();
  const cash = page.getByRole("region", { name: "Cash you need" });
  await expect(cash.getByText("Smallest down payment allowed")).toBeVisible();
  await expect(cash.getByText("$25,000", { exact: true }).first()).toBeVisible();
  await expect(cash.getByText("Keep setting aside $1,000 a month.")).toBeVisible();
  const income = page.getByRole("region", { name: "Income lenders look for" });
  await expect(income.getByText("Look at homes up to")).toBeVisible();

  await page.getByText("The Canadian rules behind this").click();
  await expect(page.getByText("Not confirmed").first()).toBeVisible();
  await expectAccessible(page);

  await page.getByRole("button", { name: "Change my numbers" }).click();
  await page.getByLabel("Saved for it so far").fill("60,000");
  await page.getByLabel("Household income per year").fill("200,000");
  await page.getByRole("button", { name: "Show my plan" }).click();
  await expect(
    page.getByRole("heading", { name: "A $500,000 home looks within reach" }),
  ).toBeVisible();
});

import { expect, type Page, test } from "@playwright/test";
import { chooseFile, expectAccessible, signUp, startDemo } from "./helpers";

async function ask(page: Page, item: string, price: string) {
  await page.getByLabel("What do you want to buy?").fill(item);
  await page.getByLabel("Price").fill(price);
  await page.getByRole("button", { name: "Can I afford it?" }).click();
}

test("the demo gets a yes, a not yet with a date, and a no", async ({ page }) => {
  await startDemo(page);
  await page.goto("/afford");
  const answer = page.getByRole("region", { name: "Answer" });

  await ask(page, "Coffee", "2");
  await expect(answer.getByText("Yes", { exact: true })).toBeVisible();

  await ask(page, "Bike", "2,600");
  await expect(answer.getByText("Not yet", { exact: true })).toBeVisible();
  await expect(answer.getByText(/you could buy it around/)).toBeVisible();
  await expect(answer.getByText("Trip to Halifax")).toBeVisible();
  await answer.getByText("How we worked this out").click();
  await expect(answer.getByText("Safety cushion", { exact: true })).toBeVisible();
  await expectAccessible(page);

  await ask(page, "Car", "90000");
  await expect(answer.getByText("No", { exact: true })).toBeVisible();
});

test("a missing price is asked for, and a price in the text is used", async ({ page }) => {
  await startDemo(page);
  await page.goto("/afford");
  await ask(page, "iPhone 15", "");
  await expect(page.getByLabel("Price")).toBeFocused();
  await expect(page.getByText("How much does it cost? We never guess.")).toBeVisible();
  await expectAccessible(page);
  await ask(page, "Lunch for $12", "");
  await expect(page.getByRole("heading", { name: /Lunch for \$12, \$12\.00/ })).toBeVisible();
});

test("a new person is asked only for what is missing", async ({ page }) => {
  await signUp(page);
  await page.goto("/afford");
  await ask(page, "Bike", "900");
  await expect(page.getByText("First we need to see your spending")).toBeVisible();

  await page.goto("/import");
  await chooseFile(
    page,
    "Date,Description,Amount\n2026-03-15,TIM HORTONS,-4.50\n2026-03-16,RENT,-900",
  );
  await page.getByLabel("Account name").fill("Chequing");
  await page.getByRole("button", { name: "Import 2 rows" }).click();
  await expect(page.getByRole("heading", { name: "2 transactions added" })).toBeVisible();

  await page.goto("/afford");
  await ask(page, "Bike", "900");
  await page.getByLabel("Your pay each time").fill("2,000");
  await page.getByLabel("Your next payday").fill("2026-04-01");
  await page.getByLabel("Money in your bank now").fill("9,000");
  await page.getByLabel(/Safety cushion/).fill("1,000");
  await page.getByRole("button", { name: "Save and get my answer" }).click();
  await expect(page.getByText("Yes", { exact: true })).toBeVisible();
});

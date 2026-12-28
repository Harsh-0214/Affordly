import { expect, type Page, test } from "@playwright/test";
import { chooseFiles, expectAccessible, signUp, startDemo } from "./helpers";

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
  await chooseFiles(page, {
    name: "march.csv",
    content: "Date,Description,Amount\n2026-03-15,TIM HORTONS,-4.50\n2026-03-16,RENT,-900",
  });
  await page.getByRole("button", { name: "Import 1 statement" }).click();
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

test("sleep on it, then let it go", async ({ page }) => {
  await signUp(page);
  await page.goto("/afford");
  await page.getByLabel("What do you want to buy?").fill("Fancy kettle");
  await page.getByRole("button", { name: "Sleep on it" }).click();
  await expect(page.getByLabel("Price")).toBeFocused();
  await page.getByLabel("Price").fill("120");
  await page.getByRole("button", { name: "Sleep on it" }).click();
  await expect(page.getByText("Fancy kettle is on your list.")).toBeVisible();

  const list = page.getByRole("region", { name: "Sleeping on it" });
  await expect(list.getByText("7 more nights")).toBeVisible();
  await list.getByRole("button", { name: "Not anymore: Fancy kettle" }).click();
  await expect(list.getByText("$120.00 back in your corner.")).toBeVisible();
  await expect(list.getByText("You let 1 thing go")).toBeVisible();
  await expectAccessible(page);
  await list.getByRole("button", { name: "Undo" }).click();
  await expect(list.getByText("7 more nights")).toBeVisible();
});

test("the overview asks once the waiting is over", async ({ page }) => {
  await startDemo(page);
  await page.getByRole("link", { name: /Slept on it\? Noise-cancelling headphones/ }).click();
  await expect(page.getByText("You slept on it. Still want it?")).toBeVisible();
});

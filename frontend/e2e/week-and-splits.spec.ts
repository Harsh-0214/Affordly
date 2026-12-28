import { expect, type Page, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, importCsv, signUp, startDemo } from "./helpers";

const DAY = 86_400_000;
const ago = (days: number) => new Date(Date.now() - days * DAY).toISOString().slice(0, 10);

const DINNER = `Date,Description,Amount
${ago(5)},TIM HORTONS,-4.00
${ago(4)},PIZZA NOVA,-90.00
${ago(2)},E-TRANSFER FROM SAM LEE,30.00
`;

async function openSplit(page: Page, shop: string) {
  await page.getByRole("button", { name: new RegExp(`^More for ${shop}`) }).click();
  await page.getByRole("menuitem", { name: /^(Split it|Change the split)$/ }).click();
  return page.getByRole("dialog");
}

test("a shared dinner counts only your part, and the friend's payment is found", async ({
  page,
}) => {
  await signUp(page);
  await importCsv(page, DINNER);
  await page.goto("/spending");
  const dialog = await openSplit(page, "Pizza Nova");
  await expect(dialog.getByLabel("Mostly for")).toHaveValue("dining");
  await dialog.getByRole("button", { name: "A friend owes me" }).click();
  await dialog.getByLabel("Who owes you").fill("Sam");
  await dialog.getByRole("button", { name: "Split it evenly" }).click();
  await expect(dialog.getByLabel("Amount")).toHaveValue("45");
  await dialog.getByLabel("Amount").fill("95");
  await dialog.getByRole("button", { name: "Save the split" }).click();
  await expect(dialog.getByRole("alert")).toContainText("$5.00 more than you paid");
  await dialog.getByLabel("Amount").fill("30");
  await expect(dialog.getByText("$60.00")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await dialog.getByRole("button", { name: "Save the split" }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByText("Eating out $60.00, Sam owes you $30.00")).toBeVisible();

  const owed = page.getByRole("region", { name: "Friends owe you $30.00" });
  await expect(owed).toContainText("Is this it?");
  await expectAccessible(page);
  await owed.getByRole("button", { name: /^Yes, that's it/ }).click();
  await expect(page.getByText("You and Sam are square")).toBeVisible();
  await expect(owed).toBeHidden();
  await expect(page.getByText("Sam paid back $30.00")).toBeVisible();

  await openSplit(page, "Pizza Nova");
  await dialog.getByRole("button", { name: "Make it one purchase again" }).click();
  await expect(page.getByText("is one purchase again, under Eating out")).toBeVisible();
  await expect(page.getByText("Sam paid back $30.00")).toBeHidden();
});

test("one purchase can be for two things", async ({ page }) => {
  await signUp(page);
  await importCsv(page, DINNER);
  await page.goto("/spending");
  const dialog = await openSplit(page, "Pizza Nova");
  await dialog.getByLabel("Also for").selectOption("giving");
  await dialog.getByLabel("Amount").fill("15.50");
  await dialog.getByRole("button", { name: "Save the split" }).click();
  await expect(page.getByText("Eating out $74.50, Gifts and donations $15.50")).toBeVisible();
  await page.getByRole("combobox", { name: "Category", exact: true }).selectOption("giving");
  await expect(page.getByRole("button", { name: /^More for Pizza Nova/ })).toBeVisible();
  await expect(page.getByText("Tim Hortons")).toBeHidden();
});

test("the week leads from the overview to one thing to do", async ({ page }) => {
  await startDemo(page);
  await page.getByRole("link", { name: /^Your week: \$/ }).click();
  await expect(page).toHaveURL("/week");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Your week");
  await expect(page.getByRole("list", { name: "Spent on each day" }).locator("li")).toHaveCount(7);
  await expect(page.getByRole("region", { name: /^(One thing|Nothing) to do$/ })).toBeVisible();
  await expect(page.getByRole("region", { name: "Also this week" })).toContainText("Bills on top");
});

test("a week needs a statement first", async ({ page }) => {
  await signUp(page);
  await page.goto("/week");
  await expect(page.getByText("Nothing to check in on yet")).toBeVisible();
  await expectAccessible(page);
});

test("a slider brings a goal closer, and can become the plan", async ({ page }) => {
  await startDemo(page);
  await page.goto("/goals");
  const panel = page.getByRole("region", { name: "What if?" });
  await panel.getByLabel("Put it toward").selectOption({ label: "Rainy day fund" });
  await expect(panel.getByRole("button", { name: "Make it the plan" })).toBeHidden();
  await panel.getByRole("slider", { name: "Less on eating out" }).fill("5000");
  await panel.getByRole("slider", { name: "Earn more" }).fill("10000");
  // $4,200 to go: 28 months at $150, and 14 at $300.
  await expect(panel).toContainText("14 months sooner");
  await expect(panel).toContainText("With $300 a month, $150 more than now");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await panel.getByRole("button", { name: "Make it the plan" }).click();
  await expect(panel).toContainText("$300.00 a month for Rainy day fund");
  await expect(panel.getByRole("slider", { name: "Earn more" })).toHaveValue("0");
  await panel.getByRole("link", { name: "Now set a limit for eating out" }).click();
  await expect(page).toHaveURL("/budget?limit=dining");
});

import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, importCsv, signUp, startDemo } from "./helpers";

const TWO_MONTHS = `Date,Description,Amount
2026-01-01,NORTHSHORE PAYROLL,3000.00
2026-01-05,TIM HORTONS #12,-90.00
2026-01-30,METRO 221,-400.00
2026-02-01,NORTHSHORE PAYROLL,3000.00
2026-02-05,TIM HORTONS #12,-20.00
2026-02-20,KABOB HUT,-14.00
2026-02-21,ORCHID HUT,-30.00
2026-02-27,KESTREL & CO,-46.50
2026-03-01,METRO 221,-12.00
`;

test("the last few shops are sorted right after an import, guesses in one press", async ({
  page,
}) => {
  await signUp(page);
  await importCsv(page, TWO_MONTHS);
  // Shops, not purchases.
  await expect(page.getByText(/^Only \d shops left that we don't know/)).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await page.getByRole("button", { name: "Accept all 2" }).click();
  await expect(page.getByText("2 shops (2 purchases) sorted just like that")).toBeVisible();
  await expect(page.getByRole("group", { name: "Category for Kabob Hut" })).toHaveCount(0);
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByRole("group", { name: "Category for Kabob Hut" })).toBeVisible();
  await page.getByRole("button", { name: "Accept all 2" }).click();
  await expect(page.getByRole("group", { name: "Category for Kabob Hut" })).toHaveCount(0);

  const last = page.getByRole("group", { name: "Category for Kestrel & Co" });
  await last.getByRole("button", { name: "Shopping" }).click();
  await expect(page.getByRole("heading", { name: "All sorted" })).toBeVisible();
  await expect(page.getByText("Every one of them is sorted into a category.")).toBeVisible();

  await page.getByRole("link", { name: "See my overview" }).click();
  await page.getByRole("link", { name: /^How February went/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "How February went" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Biggest win" })).toBeVisible();
  await expect(page.getByText(/came in|Not a cent on/).first()).toBeVisible();
  await expectAccessible(page);
  await page.getByRole("link", { name: "January" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "How January went" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Biggest win" })).toHaveCount(0);
});

test("a limit speaks up on the overview", async ({ page }) => {
  await startDemo(page);
  await page.goto("/budget?limit=dining");
  await expect(page.getByLabel("Keep this under")).toHaveValue("dining");
  await page.getByRole("button", { name: "Set limit" }).click();
  await expect(page.getByLabel("A month")).toHaveAccessibleDescription(/Enter an amount/);
  await page.getByLabel("A month").fill("1");
  await page.getByRole("button", { name: "Set limit" }).click();
  await expect(page.getByText("Deal! Eating out stays under $1 a month.")).toBeVisible();
  await expect(page.getByText("of $1, your limit")).toBeVisible();
  await page.goto("/overview");
  await expect(page.getByText(/^Eating out went .* past the \$1\.00 limit you set/)).toBeVisible();
});

test("a card shows when it will be paid off", async ({ page }) => {
  await signUp(page);
  await page.goto("/import");
  await page.evaluate(async () => {
    await fetch("/api/accounts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: "Visa", kind: "credit_card", balance_cents: 120_000 }),
    });
  });
  await page.goto("/accounts");
  await page.getByRole("link", { name: /Visa/ }).first().click();
  const plan = page.getByRole("region", { name: "Paying it off" });
  await plan.getByLabel("You pay each month").fill("100");
  await plan.getByLabel("Interest rate a year").fill("0");
  await plan.getByRole("button", { name: "Work it out" }).click();
  await expect(plan.getByText("1 year", { exact: true })).toBeVisible();
  await expect(plan.getByText("4 months sooner")).toBeVisible();
  await plan.getByLabel("Interest rate a year").fill("20.99");
  await plan.getByLabel("You pay each month").fill("10");
  await plan.getByRole("button", { name: "Work it out" }).click();
  await expect(plan.getByText("would not clear it")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});

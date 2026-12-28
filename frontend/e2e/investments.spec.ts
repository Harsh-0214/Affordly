import { expect, test } from "@playwright/test";
import { expectAccessible, signUp, startDemo } from "./helpers";

test("holdings follow the market by themselves", async ({ page }) => {
  await signUp(page);
  const holding = (symbol: string, value_cents: number) => ({
    symbol,
    quantity: 10,
    value_cents,
    cost_cents: 30_000,
  });
  // A share is $40 in the test prices, and nothing there is called NOPE.
  const put = await page.request.put("/api/investments", {
    data: {
      account_name: "TFSA",
      account_kind: "tfsa",
      holdings: [holding("XEQT", 40_000), holding("NOPE", 100)],
    },
    headers: { origin: new URL(page.url()).origin },
  });
  expect(put.status()).toBe(204);
  await page.goto("/investments");
  const account = page.getByRole("region", { name: "TFSA" });
  await expect(account.getByText("XEQT.TO up to date for you")).toBeVisible();
  await expect(account.getByText("We can't follow NOPE yet")).toBeVisible();
  await expectAccessible(page);
});

test("type a symbol and a number of shares, and the price is found for you", async ({ page }) => {
  await signUp(page);
  await page.goto("/investments");
  await page.getByRole("button", { name: "Or type them in" }).click();
  await page.getByLabel("Symbol").fill("xeqt");
  await page.getByLabel("Shares").fill("10");
  await page.getByRole("button", { name: "Use $400.00, at $40.00 a share" }).click();
  await expect(page.getByLabel("Worth now ($)")).toHaveValue("400");

  await page.getByLabel("Worth now ($)").fill("");
  await page.getByLabel("Symbol").fill("t");
  await page.getByLabel("Shares").click();
  await expect(page.getByRole("button", { name: /a share in Canada/ })).toBeVisible();
  await expect(page.getByRole("button", { name: /a share in the US/ })).toBeVisible();
  await expectAccessible(page);
});

test("the US dollar rate is only asked for when we cannot find it", async ({ page }) => {
  await signUp(page);
  await page.route("**/api/investments/usd-rate", (route) =>
    route.fulfill({ json: { rate: null } }),
  );
  await page.goto("/investments");
  await page.getByRole("button", { name: "Or type them in" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Symbol").fill("VOO");
  await dialog.getByLabel("Worth now ($)").fill("100");
  await dialog.getByLabel("Currency").selectOption("USD");
  await dialog.getByRole("button", { name: "Save holdings" }).click();
  await expect(dialog.getByText("Enter what one US dollar costs")).toBeVisible();
  await expectAccessible(page);

  await page.unroute("**/api/investments/usd-rate");
  await page.reload();
  await page.getByRole("button", { name: "Or type them in" }).click();
  await dialog.getByLabel("Symbol").fill("VOO");
  await dialog.getByLabel("Worth now ($)").fill("100");
  await dialog.getByLabel("Currency").selectOption("USD");
  await expect(dialog.getByText("$140.00")).toBeVisible();
  await dialog.getByRole("button", { name: "Save holdings" }).click();
  await expect(page.getByText("TFSA is up to date.")).toBeVisible();
});

test("shows how the day went, and the value over time", async ({ page }) => {
  await startDemo(page);
  await expect(page.getByRole("region", { name: "Investments" })).toContainText("Up $117");
  await page.goto("/investments");
  await expect(page.getByText("Up $117 (0.7%) today")).toBeVisible();
  const chart = page.getByRole("region", { name: "Worth over time" });
  await expect(chart).toContainText("$21,000.00");
  await expectAccessible(page);
});

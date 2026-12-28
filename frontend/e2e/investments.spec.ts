import { expect, test } from "@playwright/test";
import { expectAccessible, signUp } from "./helpers";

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

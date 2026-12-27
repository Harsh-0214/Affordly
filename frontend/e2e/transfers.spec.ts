import { expect, type Page, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, signUp } from "./helpers";

const STATEMENT = `Date,Description,Amount
2026-01-05,CIBC VISA 1234 PAY,-400.00
2026-02-05,CIBC VISA 1234 PAY,-500.00
2026-03-05,CIBC VISA 1234 PAY,-650.00
2026-03-08,NO FRILLS #3921,-80.00
`;

/** Someone who once filed card payments under fees, before the app knew better. */
async function onceCalledFees(page: Page) {
  await signUp(page);
  const headers = { Origin: new URL(page.url()).origin };
  const { request } = page.context();
  const imported = await request.post("/api/imports", {
    headers,
    data: {
      content: STATEMENT,
      mapping: {
        has_header: true,
        date_column: 0,
        description_column: 1,
        amount_column: 2,
        date_format: "%Y-%m-%d",
      },
      account_name: "Chequing",
      account_kind: "chequing",
    },
  });
  expect(imported.ok()).toBe(true);
  const { items } = await (await request.get("/api/transactions?search=cibc&month=2026-01")).json();
  const row = `/api/transactions/${items[0].id}`;
  // The tapped row is theirs for good. Without it, only the answer for the shop is left.
  await request.patch(`${row}/category`, { headers, data: { category: "fees" } });
  expect((await request.delete(row, { headers })).ok()).toBe(true);
}

for (const colorScheme of ["light", "dark"] as const) {
  test(`card payments once called fees become transfers in one press, ${colorScheme}`, async ({
    page,
  }) => {
    await page.emulateMedia({ colorScheme });
    await onceCalledFees(page);
    await page.goto("/overview");
    const note = page.getByRole("region", { name: "Are these just you paying yourself?" });
    await expect(note).toContainText("These 2 look like payments to your own card");
    await expect(note).toContainText("$1,150.00");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("$730");

    await note.getByRole("button", { name: "Show me" }).press("Enter");
    await expect(note.getByRole("listitem")).toHaveCount(2);
    await expect(note.getByRole("listitem").first()).toContainText("now under Bank fees");
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);

    await note.getByRole("button", { name: "Yes, they're transfers" }).click();
    await expect(page.getByText("2 payments now count as transfers")).toBeVisible();
    await expect(note).toBeHidden();
    await expect(page.getByRole("heading", { level: 1 })).toContainText("$80");
    await expectAccessible(page);

    await page.goto("/spending?search=cibc");
    const picked = page.getByLabel(/^Category for Cibc Visa/).first();
    await expect(picked.locator("option:checked")).toHaveText("Transfers and card payments");
  });
}

test("saying no leaves everything alone and is remembered", async ({ page }) => {
  await onceCalledFees(page);
  await page.goto("/sort");
  const note = page.getByRole("region", { name: "Are these just you paying yourself?" });
  await expect(note).toBeVisible();
  await expectAccessible(page);
  await note.getByRole("button", { name: "No, leave them" }).click();
  await expect(page.getByText("Everything stays where you put it")).toBeVisible();
  await page.goto("/overview");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("$730");
  await page.waitForLoadState("networkidle");
  await expect(note).toBeHidden();
});

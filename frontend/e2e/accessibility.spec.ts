import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, startDemo } from "./helpers";

const PUBLIC_PAGES = ["/", "/login", "/signup"];
const PRIVATE_PAGES = [
  "/overview",
  "/overview?month=all",
  "/months",
  "/sort",
  "/investments",
  "/spending",
  "/worth-it",
  "/ask",
  "/afford",
  "/budget",
  "/accounts",
  "/goals",
  "/house",
  "/settings",
  "/import",
];

for (const path of PUBLIC_PAGES) {
  test(`${path} meets WCAG checks and fits the screen`, async ({ page }) => {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
  });
}

for (const path of PRIVATE_PAGES) {
  test(`${path} meets WCAG checks and fits the screen when signed in`, async ({ page }) => {
    await startDemo(page);
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
  });
}

test("keyboard users can skip straight to the content", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Skip to content" });
  await expect(skip).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL("/#main");
});

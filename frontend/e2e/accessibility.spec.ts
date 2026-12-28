import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, startDemo } from "./helpers";

const PUBLIC_PAGES = ["/", "/login", "/signup"];
const PRIVATE_PAGES = [
  "/overview",
  "/overview?month=all",
  "/months",
  "/week",
  "/recap",
  "/recap/year",
  "/calendar",
  "/sort",
  "/investments",
  "/spending",
  "/worth-it",
  "/subscriptions",
  "/ask",
  "/learn",
  "/learn/fhsa",
  "/learn/mortgages",
  "/learn/nope",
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

test("pages use the whole width of a very wide window", async ({ page, isMobile }) => {
  test.skip(isMobile, "phones are never this wide");
  await page.setViewportSize({ width: 2560, height: 1270 });
  await startDemo(page);
  for (const path of [
    "/overview",
    "/subscriptions",
    "/months",
    "/week",
    "/recap",
    "/goals",
    "/ask",
    "/learn",
    "/settings",
  ]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    const main = await page.locator("main").boundingBox();
    expect(main!.x + main!.width).toBe(2560);
    await expectNoSidewaysScroll(page);
  }
});

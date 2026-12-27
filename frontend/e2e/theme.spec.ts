import { expect, type Page, test } from "@playwright/test";
import { expectAccessible, startDemo } from "./helpers";

const pageColour = (page: Page) =>
  page.evaluate(() => getComputedStyle(document.documentElement).backgroundColor);
const LIGHT = "rgb(243, 244, 247)";
const DARK = "rgb(12, 14, 20)";

test("the app follows the device until a person picks, then remembers", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  expect(await pageColour(page)).toBe(DARK);

  await page.getByRole("button", { name: "Light mode" }).click();
  await expect(page.getByRole("button", { name: "Dark mode" })).toBeVisible();
  expect(await pageColour(page)).toBe(LIGHT);

  const html = await (await page.request.get("/login")).text();
  expect(html).toContain('data-theme="light"');
  await page.reload();
  expect(await pageColour(page)).toBe(LIGHT);

  await startDemo(page);
  await page.goto("/settings");
  await expect(page.getByLabel("Colours")).toHaveValue("light");
  await page.getByLabel("Colours").selectOption("system");
  expect(await pageColour(page)).toBe(DARK);
});

test("every page is readable in dark mode", async ({ page }) => {
  test.slow(); // It checks over ten pages, one after another.
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/signup");
  await expectAccessible(page);
  await startDemo(page);
  await expectAccessible(page);
  const paths = [
    "overview?month=all",
    "months",
    "sort",
    "investments",
    "spending",
    "budget",
    "accounts",
    "ask",
    "goals",
    "house",
    "import",
    "settings",
  ];
  for (const path of paths) {
    await page.goto(`/${path}`);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    await expectAccessible(page);
  }
  await page.goto("/afford");
  for (const price of ["5", "900", "90,000"]) {
    await page.getByLabel("What do you want to buy?").fill("Thing");
    await page.getByLabel("Price").fill(price);
    await page.getByRole("button", { name: "Can I afford it?" }).click();
    await expect(page.getByRole("region", { name: "Answer" })).toContainText(`$${price}`);
    await expectAccessible(page);
  }
});

import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

export const PASSWORD = "correct horse battery";

export async function startDemo(page: Page) {
  await page.goto("/");
  await page.getByRole("button", { name: "Try the demo" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("You spent");
}

export async function turnOnAi(page: Page) {
  await page.goto("/settings");
  const saved = page.waitForResponse(
    (r) => r.url().endsWith("/api/me") && r.request().method() === "PATCH",
  );
  await page.getByLabel("Use the AI helper").check();
  await saved;
}

export async function signUp(page: Page) {
  await page.goto("/signup");
  await page.getByLabel("Email").fill(`e2e-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL("/import");
}

type Upload = { name: string; content: string | Buffer };

/** Puts files on the import page, which works out the account of each. */
export async function chooseFiles(page: Page, ...files: Upload[]) {
  await page.getByLabel(/^(Choose|Add more) files$/).setInputFiles(
    files.map(({ name, content }) => ({
      name,
      mimeType: name.endsWith(".pdf") ? "application/pdf" : "text/csv",
      buffer: Buffer.from(content),
    })),
  );
}

export async function importCsv(page: Page, content: string) {
  await page.goto("/import");
  await chooseFiles(page, { name: "chequing.csv", content });
  await page.getByRole("button", { name: "Import 1 statement" }).click();
  await expect(page.getByRole("heading", { name: /added$/ })).toBeVisible();
}

export async function expectAccessible(page: Page) {
  // Text that is still fading in has less contrast than the page a person reads.
  await page.evaluate(() =>
    Promise.allSettled(
      document
        .getAnimations()
        .filter((animation) => animation.effect?.getComputedTiming().endTime !== Infinity)
        .map((animation) => animation.finished),
    ),
  );
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(" | ")}`)).toEqual([]);
}

export async function expectNoSidewaysScroll(page: Page) {
  const extra = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(extra).toBe(0);
}

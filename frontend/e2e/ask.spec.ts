import { expect, type Page, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, signUp, startDemo } from "./helpers";

async function turnOnAi(page: Page) {
  await page.goto("/settings");
  const saved = page.waitForResponse(
    (r) => r.url().endsWith("/api/me") && r.request().method() === "PATCH",
  );
  await page.getByLabel("Use the AI helper").check();
  await saved;
}

async function ask(page: Page, question: string) {
  await page.getByLabel("Your question").fill(question);
  await page.getByRole("button", { name: "Ask", exact: true }).click();
}

test("a question gets an answer that shows its working", async ({ page }) => {
  await startDemo(page);
  await turnOnAi(page);
  await page.goto("/ask");
  await page.getByRole("button", { name: /AirPods/ }).click();
  await expect(page.getByLabel("Your question")).toHaveValue(/AirPods/);
  await expect(page.getByLabel("Your question")).toBeFocused();

  await ask(page, "Can I buy a $2 coffee and still make my trip?");
  const answer = page.getByRole("region", { name: "Answer" });
  await expect(answer.getByText("Yes", { exact: true })).toBeVisible();
  await expect(answer.getByText("Written by AI.")).toBeVisible();
  await expect(page.getByText("not financial advice")).toBeVisible();
  await answer.getByText("How I worked this out").click();
  await expect(answer.getByRole("heading", { name: "1. Your goals" })).toBeVisible();
  await expect(answer.getByRole("heading", { name: "Trip To Halifax" }).first()).toBeVisible();
  await expect(answer.locator("mark").first()).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});

test("a missing price is asked for, then used", async ({ page }) => {
  await startDemo(page);
  await turnOnAi(page);
  await page.goto("/ask");
  await ask(page, "Can I buy AirPods?");
  await expect(page.getByText("We never guess a price.")).toBeVisible();
  await expectAccessible(page);
  await page.getByLabel("Price").fill("lots");
  await page.getByRole("button", { name: "Ask with this price" }).click();
  await expect(page.getByText("Enter a price such as")).toBeVisible();
  await page.getByLabel("Price").fill("90000");
  await page.getByRole("button", { name: "Ask with this price" }).click();
  await expect(page.getByText("No", { exact: true })).toBeVisible();
});

test("it answers with the AI off, and says so", async ({ page }) => {
  await startDemo(page);
  await page.goto("/ask");
  await ask(page, "Can I buy a $2 coffee?");
  await expect(page.getByText("The AI helper is off")).toBeVisible();
  await expect(page.getByText("Yes", { exact: true })).toBeVisible();
  await expectAccessible(page);
});

test("progress and errors are shown, and a person can try again", async ({ page }) => {
  await startDemo(page);
  await page.goto("/ask");
  let release = () => {};
  const held = new Promise<void>((resolve) => (release = resolve));
  await page.route("**/api/ask", async (route) => {
    await held;
    await route.fulfill({
      status: 429,
      json: { error: { code: "too_many_requests", message: "Too many tries." } },
    });
  });
  await ask(page, "How much can I spend?");
  await expect(page.getByText("Reading your question")).toBeVisible();
  release();
  await expect(page.getByText("Too many tries.")).toBeVisible();
  await expectAccessible(page);
  await page.unroute("**/api/ask");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("region", { name: "Answer" })).toBeVisible();
});

test("a new person is asked for a statement first", async ({ page }) => {
  await signUp(page);
  await page.goto("/ask");
  await ask(page, "How much can I spend?");
  await expect(page.getByText("First we need to see your spending")).toBeVisible();
});

import { expect, test } from "@playwright/test";
import { expectAccessible, startDemo } from "./helpers";

test("decide what is a waste and what is worth it", async ({ page }) => {
  await startDemo(page);
  await page.goto("/worth-it");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("You regret about $");

  const waste = page.getByRole("region", { name: "Probably a waste" });
  await expect(waste.getByRole("heading", { name: "Monthly Fee" })).toBeVisible();
  await waste.getByRole("button", { name: "Cut back on Uber Eats" }).click();
  const cutting = page.getByRole("region", { name: "You are cutting back" });
  await expect(cutting.getByRole("heading", { name: "Uber Eats" })).toBeVisible();
  await expect(waste.getByRole("heading", { name: "Uber Eats" })).toHaveCount(0);
  const wrong = page.getByRole("region", { name: "Where it goes wrong" });
  await expect(wrong.getByText("Cutting back")).toBeVisible();

  await page.getByRole("button", { name: "Spotify Stockholm is worth it to me" }).click();
  await expect(page.getByRole("heading", { name: "Worth it to you" })).toBeVisible();
  await expectAccessible(page);

  await page.getByRole("button", { name: "Undo for Uber Eats" }).click();
  await expect(waste.getByRole("heading", { name: "Uber Eats" })).toBeVisible();
});

test("rate one shop after another with a tap", async ({ page }) => {
  await startDemo(page);
  await page.getByRole("link", { name: /Good buy or regret/ }).click();
  const deck = page.getByRole("region", { name: "Good buy or regret?" });
  const shop = deck.getByRole("heading", { level: 3 });
  const first = (await shop.textContent())!;
  await deck.getByRole("button", { name: "Regret" }).click();
  await expect(shop).not.toHaveText(first);
  await expect(deck.getByRole("status")).toContainText(`${first}: saved.`);
  await deck.getByRole("button", { name: "Undo" }).click();
  await expect(shop).toHaveText(first);

  await deck.getByRole("button", { name: "It depends" }).click();
  await deck
    .getByRole("button", { name: /^Worth it: \$/ })
    .first()
    .click();
  await expectAccessible(page);
  await deck.getByRole("button", { name: "Skip" }).click();
  await expect(shop).not.toHaveText(first);
});

test("good and bad purchases look different, and can be found", async ({ page }) => {
  await startDemo(page);
  await page.goto("/spending?search=no+frills");
  const good = page.getByRole("button", { name: /^Regret: / }).first();
  await good.click();
  await expect(good).toHaveAttribute("aria-pressed", "true");
  await page.goto("/spending");
  await page.getByLabel("How it felt").selectOption("Regrets");
  await expect(page).toHaveURL(/side=bad/);
  await expect(page.getByText("No Frills").first()).toBeVisible();
  await expect(page.getByText("Uber Eats").first()).toBeVisible();
  await expect(page.getByText("Netflix")).toHaveCount(0);
  await expectAccessible(page);
});

test("send something back and get the money", async ({ page }) => {
  await startDemo(page);
  await page.goto("/spending?search=farm+boy");
  await page
    .getByRole("button", { name: /^More for/ })
    .first()
    .click();
  await page.getByRole("menuitem", { name: "I returned it" }).click();
  const dialog = page.getByRole("dialog");
  await expectAccessible(page);
  await dialog.getByRole("button", { name: /^(Save|Watch|Track)/ }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByText("refund on the way").first()).toBeVisible();

  await page.goto("/spending");
  const refunds = page.getByRole("region", { name: /^Refunds on the way/ });
  await expect(refunds.getByRole("listitem")).toHaveCount(2);
  await refunds
    .getByRole("button", { name: /^It's back/ })
    .first()
    .click();
  await expect(refunds.getByRole("listitem")).toHaveCount(1);
});

test("see every subscription by the year, and one line for everything", async ({ page }) => {
  await startDemo(page);
  await page.goto("/subscriptions");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("a year on repeat");
  await expect(page.getByText(/^Went up \$2\.00/)).toBeVisible();
  await page.goto("/accounts");
  await expect(
    page.getByRole("region", { name: "Everything you own, minus what you owe" }),
  ).toContainText("since");
});

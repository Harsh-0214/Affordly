import { expect, test } from "@playwright/test";
import { expectAccessible, startDemo } from "./helpers";

test("decide what is a waste and what is worth it", async ({ page }) => {
  await startDemo(page);
  await page.getByRole("link", { name: "See what to cut" }).click();
  const heading = page.getByRole("heading", { level: 1 });
  await expect(heading).toContainText("a month looks wasted");
  const before = await heading.textContent();

  const waste = page.getByRole("region", { name: "Probably a waste" });
  await expect(waste.getByRole("heading", { name: "Monthly Fee" })).toBeVisible();
  await page.getByRole("button", { name: "Cut back on Uber Eats" }).click();
  const cutting = page.getByRole("region", { name: "You are cutting back" });
  await expect(cutting.getByRole("heading", { name: "Uber Eats" })).toBeVisible();
  await expect(heading).not.toHaveText(before ?? "");

  await page.getByRole("button", { name: "Spotify Stockholm is worth it to me" }).click();
  await expect(page.getByRole("heading", { name: "Worth it to you" })).toBeVisible();
  await expectAccessible(page);

  await page.getByRole("button", { name: "Undo for Uber Eats" }).click();
  await expect(heading).toHaveText(before ?? "");
});

import { expect, test } from "@playwright/test";
import { startDemo } from "./helpers";

test("change a target, reset it, and change pay", async ({ page }) => {
  await startDemo(page);
  await page.goto("/budget");
  const heading = page.getByRole("heading", { level: 1 });
  await expect(heading).toContainText("This plan leaves you");
  const before = await heading.textContent();

  await page.getByRole("button", { name: "Change target for Eating out" }).click();
  const target = page.getByLabel("Monthly target for eating out");
  await target.fill("a lot");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(target).toHaveAccessibleDescription(/Enter an amount such as/);
  await target.fill("100");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("of $100, your target")).toBeVisible();
  // The form closes once every number has been refreshed.
  await expect(target).toBeHidden();
  await expect(heading).not.toHaveText(before ?? "");

  await page.getByRole("button", { name: "Change target for Eating out" }).click();
  await page.getByRole("button", { name: "Use our suggestion" }).click();
  await expect(heading).toHaveText(before ?? "");

  await page.getByRole("button", { name: "Change pay" }).click();
  await page.getByLabel("Your pay each time").fill("900");
  await page.getByRole("button", { name: "Save pay" }).click();
  await expect(heading).toContainText("more than you earn");
  await expect(page.getByText("We trimmed the flexible ones")).toBeVisible();
});

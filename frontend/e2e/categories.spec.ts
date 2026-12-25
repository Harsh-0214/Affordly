import { expect, test } from "@playwright/test";
import { expectAccessible, startDemo } from "./helpers";

test("add a category from the dropdown, then rename and remove it", async ({ page }) => {
  await startDemo(page);
  await page.goto("/spending?search=uber+eats");
  const first = page.getByLabel(/^Category for Uber Eats/).first();
  await first.selectOption({ label: "+ Add your own category" });

  const dialog = page.getByRole("dialog", { name: "Add your own category" });
  await dialog.getByLabel("Name").fill("Shopping");
  await dialog.getByRole("button", { name: "Add category" }).click();
  await expect(dialog.getByText("already in the list")).toBeVisible();
  await expectAccessible(page);
  await dialog.getByLabel("Name").fill("Late nights");
  await dialog.getByRole("button", { name: "Add category" }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByText(/now counts? as Late nights/)).toBeVisible();
  await expect(first.locator("option:checked")).toHaveText("Late nights");

  await page.goto("/budget");
  await expect(page.getByRole("heading", { name: "Late nights" })).toBeVisible();

  await page.goto("/settings");
  await page.getByRole("button", { name: "Edit Late nights" }).click();
  await page.getByLabel("Name", { exact: true }).fill("Takeout");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await page.getByRole("button", { name: "Edit Takeout" }).click();
  await page.getByRole("button", { name: "Remove Takeout" }).click();
  await page.getByRole("button", { name: "Remove category" }).click();
  await expect(page.getByRole("heading", { name: "Takeout" })).toBeHidden();

  await page.goto("/spending?search=uber+eats");
  await expect(first.locator("option:checked")).toHaveText("Eating out");
});

import { expect, test } from "@playwright/test";
import { signUp } from "./helpers";

test("add a goal, put money in, edit it and delete it", async ({ page }) => {
  await signUp(page);
  await page.goto("/goals");
  await page.getByRole("button", { name: "Add your first goal" }).click();
  await page.getByLabel("What are you saving for?").fill("Canoe");
  await page.getByLabel("How much do you need?").fill("1,200");
  await page.getByLabel("Set aside each month").fill("100");
  await page.getByRole("button", { name: "Add goal" }).click();

  const goal = page.getByRole("listitem").filter({ hasText: "Canoe" });
  await expect(goal.getByText(/You get there in/)).toBeVisible();

  await goal.getByRole("button", { name: "Add money to Canoe" }).click();
  await goal.getByLabel(/How much did you put/).fill("300");
  await goal.getByRole("button", { name: "Add it" }).click();
  await expect(goal.getByText("$300.00 of $1,200.00")).toBeVisible();

  await goal.getByRole("button", { name: "Edit Canoe" }).click();
  await goal.getByLabel("Saved so far").fill("1200");
  await goal.getByRole("button", { name: "Save changes" }).click();
  await expect(goal.getByText("You did it")).toBeVisible();

  await goal.getByRole("button", { name: "Delete Canoe" }).click();
  await goal.getByRole("button", { name: "Delete goal" }).click();
  await expect(page.getByText("What are you saving for?")).toBeVisible();
  await expect(goal).toHaveCount(0);
});

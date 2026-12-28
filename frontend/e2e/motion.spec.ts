import { expect, test } from "@playwright/test";
import { expectAccessible, startDemo } from "./helpers";

test("the spending line can be read day by day with the keyboard or a pointer", async ({
  page,
}) => {
  await startDemo(page);
  await page.getByRole("button", { name: /^Customize/ }).click();
  await page.getByRole("checkbox", { name: "Spending chart" }).check();
  await page.getByRole("button", { name: "Save" }).click();
  const slider = page.getByRole("slider", { name: /Spending by day/ });
  await slider.focus();
  await page.keyboard.press("Home");
  await expect(slider).toHaveAttribute("aria-valuetext", /^\w+ 1: \$[\d,.]+ spent so far/);

  const chart = page.getByRole("figure").filter({ has: slider });
  const lastDay = await slider.getAttribute("max");
  await slider.blur();
  await expect(chart).toContainText(new RegExp(`\\w+ ${lastDay}\\$`));
  const box = (await slider.boundingBox())!;
  await page.mouse.move(box.x + 1, box.y + box.height / 2);
  await expect(slider).toHaveValue("1");
});

test("the example on the home page answers yes, not yet and no", async ({ page }) => {
  await page.goto("/");
  for (const [item, verdict] of [
    [/Dinner out/, "Yes"],
    [/A new bike/, "Not yet"],
    [/A hot tub/, "No"],
  ] as const) {
    await page.getByRole("button", { name: item }).click();
    await expect(page.getByText(verdict, { exact: true })).toBeVisible();
    await expectAccessible(page);
  }
});

test("nothing moves for people who ask for less motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await startDemo(page);
  const longest = await page.evaluate(() =>
    Math.max(
      0,
      ...document.getAnimations().map((a) => Number(a.effect?.getComputedTiming().endTime)),
    ),
  );
  expect(longest).toBeLessThan(1);
});

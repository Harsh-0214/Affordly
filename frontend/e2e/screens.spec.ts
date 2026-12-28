import { expect, test } from "@playwright/test";
import { startDemo } from "./helpers";

test("a page scrolls one part at a time", async ({ page, isMobile }) => {
  await startDemo(page);
  await page.goto("/worth-it");
  await page.waitForLoadState("networkidle");
  const tops = () =>
    page.evaluate(() =>
      [...document.querySelectorAll<HTMLElement>(".snap-start")].map((part) => part.offsetTop),
    );
  await expect.poll(async () => (await tops()).length).toBeGreaterThan(2);
  const [, second] = await tops();
  const y = () => page.evaluate(() => Math.round(scrollY));
  if (isMobile) {
    const cdp = await page.context().newCDPSession(page);
    await cdp.send("Input.synthesizeScrollGesture", { x: 180, y: 500, yDistance: -400 });
  } else {
    await page.mouse.move(700, 500);
    await page.mouse.wheel(0, 120);
  }
  await expect.poll(y).toBe(second);
  if (isMobile) return;

  const parts = page.getByRole("navigation", { name: "Parts of this page" });
  await expect(parts.getByRole("button", { name: "Jump to part 2" })).toHaveAttribute(
    "aria-current",
    "true",
  );
  await parts.getByRole("button", { name: "Top of the page" }).click();
  await expect.poll(y).toBe(0);
});

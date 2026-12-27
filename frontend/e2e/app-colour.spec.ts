import { expect, type Page, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, startDemo } from "./helpers";

const PICKS = {
  yellow: "#ffe600",
  blue: "#0066ff",
  purple: "#9500ff",
  red: "#ff0000",
  grey: "#ffffff",
};

/** The colours on screen now, worked out by the browser from the tokens. */
const onScreen = (page: Page) =>
  page.evaluate(() => {
    const probe = document.body.appendChild(document.createElement("i"));
    const names =
      "accent tint action slab on-slab night marker chart share-1 go in wait stop canvas";
    const read = names.split(" ").map((name) => {
      probe.style.color = `var(--color-${name})`;
      return [name, getComputedStyle(probe).color] as const;
    });
    probe.remove();
    return Object.fromEntries(read);
  });

async function pick(page: Page, value: string) {
  await page.context().addCookies([{ name: "accent", value, url: new URL(page.url()).origin }]);
}

async function openSettings(page: Page) {
  await page.goto("/settings");
  await expect(page.getByRole("region", { name: "App colour" })).toBeVisible();
}

test("the app changes colour mid-drag, keeps it, and goes back to exactly today's green", async ({
  page,
}) => {
  const blocked: string[] = [];
  page.on("console", (message) => {
    if (/content.security|hydrat/i.test(message.text())) blocked.push(message.text());
  });
  await startDemo(page);
  await openSettings(page);
  const html = page.locator("html");
  await expect(html).not.toHaveAttribute("style");
  const green = await onScreen(page);

  const wheel = page.getByTestId("colour-wheel");
  await wheel.scrollIntoViewIfNeeded();
  const box = (await wheel.boundingBox())!;
  const middle = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
  await page.mouse.move(middle.x + 5, middle.y);
  await page.mouse.down();
  await page.mouse.move(middle.x - 90, middle.y + 10, { steps: 4 });
  await expect.poll(async () => (await onScreen(page)).slab).not.toBe(green.slab);
  const first = await onScreen(page);
  expect(await page.context().cookies()).not.toContainEqual(
    expect.objectContaining({ name: "accent" }),
  );

  // Letting go outside the wheel still counts, at full strength.
  await page.mouse.move(middle.x - 130, middle.y - 75, { steps: 4 });
  await expect.poll(async () => (await onScreen(page)).slab).not.toBe(first.slab);
  await page.mouse.up();
  await expect(page.getByLabel("Strength")).toHaveValue("100");
  const picked = await onScreen(page);
  for (const name of ["go", "in", "wait", "stop", "canvas"]) {
    expect(picked[name], name).toBe(green[name]);
  }

  const cookie = (await page.context().cookies()).find(({ name }) => name === "accent")!;
  expect(cookie.value).toMatch(/^#[0-9a-f]{6}$/);
  const source = await (await page.request.get("/login")).text();
  expect(source).toMatch(/<html[^>]* style="[^"]*--color-slab:#[0-9a-f]{6}/);

  await page.reload();
  await expect(page.getByLabel("Strength")).toHaveValue("100");
  expect(await onScreen(page)).toEqual(picked);

  await page.getByRole("button", { name: "Back to green" }).click();
  await expect(html).not.toHaveAttribute("style");
  expect(await onScreen(page)).toEqual(green);
  await page.reload();
  await expect(html).not.toHaveAttribute("style");
  expect(await onScreen(page)).toEqual(green);
  expect(blocked).toEqual([]);
});

test("the keyboard does all the wheel does", async ({ page }) => {
  await startDemo(page);
  await openSettings(page);
  const before = await onScreen(page);
  const colour = page.getByLabel("Colour", { exact: true });
  await colour.focus();
  await page.keyboard.press("End");
  await page.keyboard.press("ArrowLeft");
  await expect(colour).toHaveAttribute("aria-valuetext", "Red");
  await page.keyboard.press("Tab");
  await expect(page.getByLabel("Strength")).toBeFocused();
  await page.keyboard.press("End");
  await expect.poll(async () => (await onScreen(page)).slab).not.toBe(before.slab);
  await page.reload();
  await expect(colour).toHaveAttribute("aria-valuetext", "Red");
  await expect(page.getByLabel("Strength")).toHaveValue("100");

  await page.getByRole("button", { name: "Back to green" }).press("Enter");
  await expect(page.getByRole("status")).toHaveText("The app is back to its original green.");
  await expect(colour).toHaveAttribute("aria-valuetext", "Green");
  expect(await onScreen(page)).toEqual(before);
});

test("a cookie that is not a plain colour is ignored", async ({ page }) => {
  await page.goto("/login");
  for (const value of ["red", "#ABCDEF", "#ff0000}body{display:none", "url(//evil.example)"]) {
    await pick(page, value);
    await page.goto("/login");
    await expect(page.locator("html")).not.toHaveAttribute("style");
  }
});

for (const [name, value] of Object.entries(PICKS)) {
  for (const colorScheme of ["light", "dark"] as const) {
    test(`${name} is readable in ${colorScheme} mode`, async ({ page }) => {
      test.slow(); // It checks many pages, one after another.
      await page.emulateMedia({ colorScheme });
      await page.goto("/login");
      await pick(page, value);
      await page.goto("/");
      await expectAccessible(page);
      await startDemo(page);
      for (const path of ["overview", "months", "spending", "accounts", "learn", "settings"]) {
        await page.goto(`/${path}`);
        await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
        await page.waitForLoadState("networkidle");
        await expectAccessible(page);
      }
      await expectNoSidewaysScroll(page);
      await page.goto("/afford");
      for (const price of ["5", "90,000"]) {
        await page.getByLabel("What do you want to buy?").fill("Thing");
        await page.getByLabel("Price").fill(price);
        await page.getByRole("button", { name: "Can I afford it?" }).click();
        await expect(page.getByRole("region", { name: "Answer" })).toContainText(`$${price}`);
        await expectAccessible(page);
      }
    });
  }
}

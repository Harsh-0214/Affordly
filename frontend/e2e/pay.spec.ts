import { expect, type Page, test } from "@playwright/test";
import {
  chooseFiles,
  expectAccessible,
  expectNoSidewaysScroll,
  signUp,
  startDemo,
} from "./helpers";

const NOTE = "Is this your pay?";

/** A date some days from now, where the person is. */
function day(offset: number): string {
  const date = new Date();
  date.setDate(date.getDate() + offset);
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Toronto" }).format(date);
}

async function importPay(page: Page, amounts = ["1720.00", "1720.00", "1720.00", "1720.00"]) {
  const pay = amounts.map((cents, n) => `${day(-4 - 14 * n)},NORTHSHORE DESIGN PAYROLL,${cents}`);
  const spent = [3, 33, 63].flatMap((ago) => [
    `${day(-ago)},MAPLEVIEW RENT,-900.00`,
    `${day(-ago - 2)},CINEPLEX #7402,-200.00`,
  ]);
  await chooseFiles(page, {
    name: "chequing.csv",
    content: ["Date,Description,Amount", ...pay, ...spent].join("\n"),
  });
  await page.getByRole("button", { name: "Import 1 statement" }).click();
  await expect(page.getByRole("heading", { name: /transactions added/ })).toBeVisible();
}

async function checkBothThemes(page: Page) {
  for (const colorScheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme });
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
  }
}

test("pay is recognized after an import, and one press fills it in", async ({ page }) => {
  await signUp(page);
  await importPay(page);
  const note = page.getByRole("region", { name: NOTE });
  await expect(note).toContainText(
    /Looks like Northshore Design pays you \$1,720 every two weeks, next on/,
  );
  await checkBothThemes(page);

  await page.goto("/overview");
  await expect(note).toBeVisible();
  await checkBothThemes(page);
  await note.getByRole("button", { name: "Use it" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Payday is on the calendar" }),
  ).toBeVisible();
  await expect(note).toBeHidden();

  await page.goto("/budget");
  await expect(page.getByText("Based on $1,720.00 every two weeks")).toBeVisible();
  await page.goto("/spending?category=pay");
  await expect(page.getByText(/northshore design payroll/i).first()).toBeVisible();
});

test("the pay we found can be changed first", async ({ page }) => {
  await signUp(page);
  await importPay(page, ["1700.00", "1500.00", "1890.00", "1650.00"]);
  await page.goto("/overview");
  const note = page.getByRole("region", { name: NOTE });
  await expect(note).toContainText("about $1,650 every two weeks");
  await note.getByRole("button", { name: "Change it" }).click();
  const form = page.getByRole("region", { name: "Make it match your pay" });
  await expect(form.getByLabel("Your pay each time")).toHaveValue("1650");
  await expect(form.getByLabel("Your next payday")).toHaveValue(day(10));
  await checkBothThemes(page);
  await form.getByLabel("Your pay each time").fill("1,600");
  await form.getByRole("button", { name: "Save my pay" }).click();
  await expect(page.getByText("Payday is on the calendar")).toBeVisible();
  await page.goto("/settings");
  await expect(page.getByLabel(/Your pay each time/)).toHaveValue("1600");
});

test("not now is remembered, and settings still has the pay", async ({ page }) => {
  await signUp(page);
  await importPay(page);
  await page.goto("/overview");
  await page.getByRole("button", { name: "Not now" }).click();
  await expect(page.getByText("No problem, we'll leave it.")).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("You spent");
  await page.waitForLoadState("networkidle");
  await expect(page.getByText(NOTE)).toBeHidden();

  await page.goto("/settings");
  const panel = page.getByRole("region", { name: "Work and pay" });
  await expect(panel.getByLabel(/Your pay each time/)).toHaveValue("");
  await panel.getByRole("button", { name: "Use the pay from Northshore Design" }).click();
  await expect(panel.getByText("In use")).toBeVisible();
  await expect(panel.getByLabel(/Your pay each time/)).toHaveValue("1720");
});

test("work status and pay can be typed in, and pay is optional", async ({ page }) => {
  await signUp(page);
  await page.goto("/settings");
  const panel = page.getByRole("region", { name: "Work and pay" });
  const status = panel.getByLabel("What does work look like right now?");
  await status.selectOption("Studying");
  await expect(panel.getByText(/If it comes regularly, it counts/)).toBeVisible();
  const save = panel.getByRole("button", { name: "Save work and pay" });
  await save.click();
  await expect(panel.getByText("Saved. Your budget and plans are up to date.")).toBeVisible();

  await status.selectOption("Working part time");
  await panel.getByLabel(/Your pay each time/).fill("lots");
  await save.click();
  await expect(panel.getByLabel(/Your pay each time/)).toHaveAccessibleDescription(/such as 1,250/);
  await panel.getByLabel(/Your pay each time/).fill("640");
  await panel.getByLabel("How often you are paid").selectOption("Every week");
  await panel.getByLabel(/Your next payday/).fill(day(5));
  await save.click();
  await expect(panel.getByText("Saved.")).toBeVisible();
  await page.reload();
  await expect(status).toHaveValue("part_time");
  await expect(panel.getByLabel(/Your pay each time/)).toHaveValue("640");
  await expect(panel.getByLabel("How often you are paid")).toHaveValue("weekly");
  await expect(panel.getByLabel(/Your next payday/)).toHaveValue(day(5));
});

test("being between jobs gives real answers with no payday in them", async ({ page }) => {
  await startDemo(page);
  await page.goto("/settings");
  const panel = page.getByRole("region", { name: "Work and pay" });
  await panel.getByLabel("What does work look like right now?").selectOption("Between jobs");
  await expect(panel.getByText(/That's okay. We'll plan with what you have/)).toBeVisible();
  // The old pay does not stay behind.
  await expect(panel.getByLabel(/Other money/)).toHaveValue("");
  await checkBothThemes(page);
  await panel.getByRole("button", { name: "Save work and pay" }).click();
  await expect(panel.getByText("Saved.")).toBeVisible();

  await page.goto("/budget");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("A month costs you about");
  await expect(page.getByRole("region", { name: "Making it last" })).toContainText(/about 1 month/);
  await checkBothThemes(page);

  await page.goto("/goals");
  await expect(page.getByText(/Pausing your goals while you're between jobs/)).toBeVisible();
  await expect(page.getByText(/dates will slip/)).toBeHidden();
  await checkBothThemes(page);

  await page.goto("/overview");
  await expect(page.getByText("For the next 30 days, until")).toBeVisible();
  await expect(page.getByText(NOTE)).toBeHidden();
  await checkBothThemes(page);

  await page.goto("/afford");
  await expect(page.getByRole("button", { name: "Update my numbers" })).toBeVisible();
  await page.getByLabel("What do you want to buy?").fill("Bike");
  await page.getByLabel("Price").fill("2600");
  await page.getByRole("button", { name: "Can I afford it?" }).click();
  const answer = page.getByRole("region", { name: "Answer" });
  await expect(answer.getByText("No", { exact: true })).toBeVisible();
  await expect(answer).toContainText("ask again once pay starts");
  await answer.getByText("How we worked this out").click();
  await expect(answer.getByText("Regular pay, for now")).toBeVisible();
  await expect(answer).not.toContainText(/payday/i);
  await checkBothThemes(page);
});

test("a form that asks for pay takes between jobs for an answer", async ({ page }) => {
  await signUp(page);
  await importPay(page, []);
  await page.goto("/budget");
  await page.getByLabel("I'm between jobs right now").check();
  await expect(page.getByLabel("Your pay each time")).toBeHidden();
  await checkBothThemes(page);
  await page.getByRole("button", { name: "Show my budget" }).click();
  await expect(page.getByRole("region", { name: "Making it last" })).toBeVisible();
  await page.getByRole("button", { name: "Add pay" }).click();
  await expect(page.getByLabel("I'm between jobs right now")).not.toBeChecked();
  await page.getByLabel("Your pay each time").fill("2,000");
  await page.getByRole("button", { name: "Save pay" }).click();
  await expect(page.getByRole("region", { name: "How it adds up" })).toBeVisible();
});

test("pay that differs from what was typed is asked about, never swapped", async ({ page }) => {
  await signUp(page);
  await page.goto("/settings");
  const panel = page.getByRole("region", { name: "Work and pay" });
  await panel.getByLabel(/Your pay each time/).fill("1200");
  await panel.getByRole("button", { name: "Save work and pay" }).click();
  await expect(panel.getByText("Saved.")).toBeVisible();
  await page.goto("/import");
  await importPay(page);
  const changed = page.getByRole("region", { name: "Did your pay change?" });
  await expect(changed).toContainText(/You told us \$1,200.00 every two weeks/);
  await page.goto("/settings");
  await expect(panel.getByLabel(/Your pay each time/)).toHaveValue("1200");
});

test("old pay is not offered between jobs, and a new job is good news", async ({ page }) => {
  await signUp(page);
  await page.goto("/settings");
  const panel = page.getByRole("region", { name: "Work and pay" });
  const status = panel.getByLabel("What does work look like right now?");
  await status.selectOption("Between jobs");
  await panel.getByRole("button", { name: "Save work and pay" }).click();
  await expect(panel.getByText("Saved.")).toBeVisible();
  await page.goto("/import");
  await importPay(page);
  await page.goto("/overview");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("You spent");
  const news = page.getByRole("region", { name: "Did something new come along?" });
  await expect(news).toBeHidden();

  // A new job takes weeks to show up, so stand in for the server's answer here.
  await page.route("**/api/pay", async (route) => {
    const pay = await (await route.fetch()).json();
    await route.fulfill({
      json: { ...pay, offer: { ...pay.sources[0], name: "KESTREL" } },
    });
  });
  await page.reload();
  await expect(news).toContainText("Looks like Kestrel is paying you $1,720 every two weeks");
  await news.getByRole("button", { name: "Use it" }).click();
  await expect(page.getByText("Payday is on the calendar")).toBeVisible();
  await page.goto("/settings");
  await expect(status).toHaveValue("");
  await expect(panel.getByLabel(/Your pay each time/)).toHaveValue("1720");
});

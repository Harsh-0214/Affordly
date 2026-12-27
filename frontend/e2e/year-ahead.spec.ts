import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, importCsv, signUp, startDemo } from "./helpers";

function wholeYear(year: number) {
  const rows = Array.from({ length: 12 }, (_, index) => {
    const month = String(index + 1).padStart(2, "0");
    const last = new Date(Date.UTC(year, index + 1, 0)).getUTCDate();
    return [
      `${year}-${month}-01,NORTHSHORE PAYROLL,2000.00`,
      `${year}-${month}-05,TIM HORTONS,-10.00`,
      `${year}-${month}-${last},TIM HORTONS,-20.00`,
    ].join("\n");
  });
  return `Date,Description,Amount\n${rows.join("\n")}\n`;
}

test("a whole year is wrapped up, and leads back to its months", async ({ page }) => {
  await signUp(page);
  await importCsv(page, wholeYear(2025));
  await page.goto("/overview");
  await page.getByRole("link", { name: /That is a wrap on 2025/ }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Your 2025");
  await expect(page.getByRole("heading", { name: "Your best month" })).toBeVisible();
  await expect(page.getByText("saw you 24 times")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("link", { name: /^February/ }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("How February went");
  await page.getByRole("link", { name: "Your 2025" }).click();
  await expect(page).toHaveURL("/recap/year?year=2025");
});

test("too few months ask for more statements", async ({ page }) => {
  await signUp(page);
  await page.goto("/recap/year");
  await expect(page.getByRole("heading", { name: "Not enough months yet" })).toBeVisible();
});

test("a payment that is added shows up on the calendar", async ({ page }) => {
  await startDemo(page);
  await page.goto("/calendar");
  await expect(page.getByRole("heading", { name: "What each pay covers" })).toBeVisible();
  await page.getByRole("button", { name: "Next month" }).click();
  await expect(page).toHaveURL(/month=\d{4}-\d\d/);
  const month = new URL(page.url()).searchParams.get("month") ?? "";
  await page.getByRole("button", { name: "Add a payment" }).click();
  const form = page.getByRole("dialog");
  await form.getByLabel("What is it for?").fill("Dentist visit");
  await form.getByLabel("How much each time?").fill("180");
  await form.getByLabel("How often?").selectOption("once");
  await form.getByLabel("When is the next one?").fill(`${month}-15`);
  await form.locator("button[type=submit]").click();
  await expect(form).toBeHidden();
  await expect(page.getByText("Dentist visit").filter({ visible: true })).toHaveCount(1);
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});

test("take on a challenge and drop it again", async ({ page }) => {
  await startDemo(page);
  await page.goto("/goals");
  const join = page.getByRole("button", { name: /^I'm in: / });
  await expect(join).toHaveCount(3);
  await join.first().click();
  const drop = page.getByRole("button", { name: /^Drop this one: / });
  await expect(drop).toBeVisible();
  await expect(join).toHaveCount(2);
  await expectAccessible(page);
  await page.goto("/overview");
  await expect(page.getByText(/^Starts .* Rest up\.$/)).toBeVisible();
  await page.goto("/goals");
  await drop.click();
  await expect(join).toHaveCount(3);
});

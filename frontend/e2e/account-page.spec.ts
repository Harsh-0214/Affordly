import { expect, type Page, test } from "@playwright/test";
import {
  chooseFiles,
  expectAccessible,
  expectNoSidewaysScroll,
  signUp,
  startDemo,
} from "./helpers";

/** Through the page, so the request has its cookie and comes from the right place. */
async function addAccount(page: Page, name: string, kind: string, cents: number) {
  const status = await page.evaluate(
    async (body) => {
      const headers = { "Content-Type": "application/json" };
      const reply = await fetch("/api/accounts", {
        method: "POST",
        headers,
        body: JSON.stringify(body),
      });
      return reply.status;
    },
    { name, kind, balance_cents: cents },
  );
  expect(status).toBe(204);
}

for (const colorScheme of ["light", "dark"] as const) {
  test(`every kind of account opens from the list in ${colorScheme} mode`, async ({ page }) => {
    test.slow(); // Eight pages, one after another.
    await page.emulateMedia({ colorScheme });
    await startDemo(page);
    await addAccount(page, "Car loan", "loan", 1_200_000);
    await addAccount(page, "First home", "fhsa", 800_000);
    await addAccount(page, "Retirement", "rrsp", 0);
    await addAccount(page, "Broker", "investment", 50_000);
    const drawn = ["Everyday chequing", "Savings", "TFSA", "Visa card"];
    for (const name of [...drawn, "Car loan", "First home", "Retirement", "Broker"]) {
      await page.goto("/accounts");
      await page.getByRole("main").getByRole("link", { name, exact: true }).click();
      await expect(page).toHaveURL(/\/accounts\/[0-9a-f-]{36}$/);
      await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);
      await expect(page.getByRole("slider")).toHaveCount(drawn.includes(name) ? 1 : 0);
      await page.waitForLoadState("networkidle");
      await expectAccessible(page);
      await expectNoSidewaysScroll(page);
    }
  });
}

test("the list says how each account is doing", async ({ page }) => {
  await startDemo(page);
  await page.goto("/accounts");
  const savings = page.getByRole("region", { name: "Savings", exact: true });
  await expect(savings.getByText(/^Up \$\d+ since \w+ \d+$/)).toBeVisible();
  await expect(savings.getByText(/^Up \$5,580 since/)).toBeVisible();
  const card = page.getByRole("region", { name: "Credit cards and loans" });
  await expect(
    card.getByText(/^(Up \$[\d,]+ since .+|Down \$[\d,]+ since .+, nice work)$/),
  ).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});

test("the chart can be read with the keyboard, and the page leads to every transaction", async ({
  page,
}) => {
  await startDemo(page);
  await page.goto("/accounts");
  await page.getByRole("link", { name: "Everyday chequing" }).click();
  const chart = page.getByRole("slider", { name: "Balance, day by day" });
  await chart.focus();
  await expect(chart).toHaveAttribute("aria-valuetext", /\$4,490\.00, a balance you gave us$/);
  await page.keyboard.press("Home");
  await expect(chart).toHaveAttribute("aria-valuetext", /, worked out from your statements$/);

  const months = page.getByRole("region", { name: "Money in and money out" });
  await expect(months.getByRole("columnheader", { name: "Money in" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Where it goes" })).toContainText("Housing");
  await page.getByRole("link", { name: /^See all \d+ transactions$/ }).click();
  await expect(page).toHaveURL(/\/spending\?account=[0-9a-f-]{36}$/);
  await expect(page.getByLabel("Account")).not.toHaveValue("");
});

test("a card talks about what is owed, and investments about what they hold", async ({ page }) => {
  await startDemo(page);
  await page.goto("/accounts");
  await page.getByRole("link", { name: "Visa card" }).click();
  const months = page.getByRole("region", { name: "Payments and purchases" });
  await expect(months.getByRole("columnheader", { name: "Purchases and fees" })).toBeVisible();
  await expect(page.getByRole("slider", { name: "What you owed, day by day" })).toHaveAttribute(
    "aria-valuetext",
    /\$630\.00 owed/,
  );
  await page.getByRole("link", { name: "All accounts" }).click();
  await page.getByRole("link", { name: "TFSA" }).click();
  const holdings = page.getByRole("region", { name: "What's in it" });
  await expect(holdings).toContainText("XEQT");
  await expect(holdings).toContainText("on the ones we know the price you paid for");
  await expect(page.getByText("Worked out from your statements")).toHaveCount(0);
});

test("add a balance to see the line, then rename and remove the account", async ({ page }) => {
  await signUp(page);
  const day = (ago: number) => new Date(Date.now() - ago * 86_400_000).toISOString().slice(0, 10);
  await chooseFiles(page, {
    name: "chequing.csv",
    content: `Date,Description,Amount\n${day(9)},METRO #12,-50.00\n${day(5)},PAYROLL,1000.00\n${day(2)},TIM HORTONS #1,-5.00\n`,
  });
  await page.getByRole("button", { name: /^Import/ }).click();
  await expect(page.getByRole("heading", { level: 1 })).not.toHaveText("Import files");
  await page.goto("/accounts");
  await page.getByRole("region", { name: "Everyday money" }).getByRole("link").click();
  await expect(page.getByText("Add today's balance and we'll draw this in.")).toBeVisible();
  await expect(page.getByRole("slider")).toHaveCount(0);
  await expectAccessible(page);

  await page.getByRole("button", { name: "Add a balance" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Name").fill("Joint");
  await dialog.getByLabel("How much is in it?").fill("2000");
  await expectAccessible(page);
  await dialog.getByRole("button", { name: "Save changes" }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Joint");
  await page.getByRole("slider").focus();
  await page.keyboard.press("Home");
  await expect(page.getByRole("slider")).toHaveAttribute("aria-valuetext", /: \$1,005\.00, worked/);

  await page.getByRole("button", { name: "Edit Joint" }).click();
  await dialog.getByRole("button", { name: "Remove Joint" }).click();
  await expect(dialog).toContainText("Remove this account and its 3 transactions?");
  await dialog.getByRole("button", { name: "Remove account" }).click();
  await expect(page).toHaveURL(/\/accounts$/);
  await expect(page.getByRole("button", { name: "Add an everyday account" })).toBeVisible();
});

test("an account that is not there, or not yours, gets a friendly page", async ({ page }) => {
  await startDemo(page);
  await page.goto("/accounts");
  const link = page.getByRole("link", { name: "Visa card" });
  const path = (await link.getAttribute("href"))!;
  await signUp(page);
  for (const address of [path, "/accounts/nope"]) {
    await page.goto(address);
    await expect(page.getByRole("heading", { name: "We can't find that account" })).toBeVisible();
    await expect(page.getByRole("main")).not.toContainText("Visa card");
  }
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("link", { name: "See all accounts" }).click();
  await expect(page).toHaveURL(/\/accounts$/);
});

test("a balance that was wrong can be taken out", async ({ page }) => {
  await startDemo(page);
  await page.goto("/accounts");
  await page.getByRole("link", { name: "TFSA" }).click();
  const chart = page.getByRole("slider");
  await expect(chart).toHaveAttribute("max", "6");
  await page.getByText("The balances behind this").last().click();
  await expect(page.getByText("Your balance now")).toBeVisible();
  const wrong = page.getByRole("button", { name: /^That one's not right/ });
  await expect(wrong).toHaveCount(6);
  await wrong.first().click();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("button", { name: "Remove it" }).click();
  await expect(wrong).toHaveCount(5);
  await expect(chart).toHaveAttribute("max", "5");
});

test("transactions newer than the balance never suggest saving less than zero", async ({
  page,
}) => {
  await signUp(page);
  const day = (ago: number) => new Date(Date.now() - ago * 86_400_000).toISOString().slice(0, 10);
  const open = async (kind: string, amount: string) => {
    const name = `Test ${kind}`;
    const status = await page.evaluate(
      async (body) => {
        const headers = { "Content-Type": "application/json" };
        const options = { method: "POST", headers, body: JSON.stringify(body) };
        return (await fetch("/api/imports", options)).status;
      },
      {
        content: `Date,Description,Amount\n${day(6)},A,-1.00\n${day(2)},B,${amount}\n`,
        mapping: {
          has_header: true,
          date_column: 0,
          description_column: 1,
          amount_column: 2,
          date_format: "%Y-%m-%d",
        },
        account_name: name,
        account_kind: kind,
        balance: { cents: 10_000, as_of: day(5) },
      },
    );
    expect(status).toBeLessThan(300);
    await page.goto("/accounts");
    await page.getByRole("link", { name }).click();
    return page.getByText("Your transactions carry on to");
  };
  const card = await open("credit_card", "150.00");
  await expect(card).toContainText("$50.00 in credit");
  await expect(card).not.toContainText("press Edit");
  const chequing = await open("chequing", "-150.00");
  await expect(chequing).toContainText("-$50.00");
  await expect(chequing).not.toContainText("press Edit");
  const savings = await open("savings", "50.00");
  await expect(savings).toContainText("$150.00. If your bank agrees, press Edit and save that.");

  await page.getByRole("button", { name: "Edit Test savings" }).click();
  const fresh = page.getByText("This starts the balance history fresh.");
  await expect(fresh).toHaveCount(0);
  await page.getByLabel("Type of account").selectOption("Loan or line of credit");
  await expect(fresh).toBeVisible();
  await expectAccessible(page);
});

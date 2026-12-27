import { expect, type Page, test } from "@playwright/test";
import { chooseFiles, expectAccessible, expectNoSidewaysScroll, signUp } from "./helpers";

const day = (place: number) =>
  `2026-${String(1 + Math.floor(place / 28)).padStart(2, "0")}-${String(1 + (place % 28)).padStart(2, "0")}`;

/** 120 rows that say paydirect, which is three pages, each from a shop of its own, and coffee. */
const NAMES = ["LUCKY", "TICKETS", "NORTH", "RIVER"];
const STATEMENT = [
  "Date,Description,Amount",
  ...Array.from({ length: 120 }, (_, place) =>
    [day(place), `PAYDIRECT*${NAMES[place % 4]}`, `-${10 + (place % 7)}.00`].join(","),
  ),
  `${day(121)},TIM HORTONS #12,-4.50`,
].join("\n");

async function importCsv(page: Page, content: string) {
  await page.goto("/import");
  await chooseFiles(page, { name: "chequing.csv", content });
  await page.getByRole("button", { name: "Import 1 statement" }).click();
  await expect(page.getByRole("heading", { name: /added$/ })).toBeVisible();
}

async function checkLooks(page: Page) {
  for (const scheme of ["dark", "light"] as const) {
    await page.emulateMedia({ colorScheme: scheme });
    await expectAccessible(page);
  }
  await expectNoSidewaysScroll(page);
}

const bar = (page: Page) => page.getByRole("region", { name: "Sort what you picked" });

async function newCategory(page: Page, name: string, button: string) {
  await bar(page)
    .getByLabel("Category for everything you picked")
    .selectOption({ label: "+ Add your own category" });
  const dialog = page.getByRole("dialog", { name: "Add your own category" });
  await dialog.getByLabel("Name").fill(name);
  await dialog.getByRole("button", { name: button }).click();
}

async function findPaydirect(page: Page) {
  await page.goto("/spending");
  await page.getByLabel("Search").fill("paydirect");
  await expect(page.getByText(/^120 transactions/)).toBeVisible();
}

test("search, select all, add a category, assign, and undo", async ({ page }) => {
  await signUp(page);
  await importCsv(page, STATEMENT);
  await findPaydirect(page);

  await page.getByLabel("Select all on this page").check();
  await expect(bar(page)).toContainText("50 transactions picked");
  await page.getByRole("button", { name: "Select all 120 that match" }).click();
  await expect(bar(page)).toContainText("120 transactions picked");
  await expect(bar(page).getByLabel("Category for everything you picked")).toBeInViewport();
  await checkLooks(page);

  const scrolled = await page.evaluate(() => scrollY);
  await newCategory(page, "Gambling", "Add and assign");
  const done = page.getByText("120 transactions now count as Gambling.");
  await expect(done).toBeInViewport();
  expect(await page.evaluate(() => scrollY)).toBe(scrolled);
  const first = page.getByLabel(/^Category for Paydirect/).first();
  await expect(first.locator("option:checked")).toHaveText("Gambling");
  await checkLooks(page);

  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByText("Everything is back the way it was.")).toBeVisible();
  await expect(first.locator("option:checked")).toHaveText("Not sorted yet");
  await page.getByLabel("Category", { exact: true }).selectOption("uncategorized");
  await expect(page.getByText(/^120 transactions/)).toBeVisible();
});

test("a rule sorts what says paydirect, but not the odd one out", async ({ page }) => {
  await signUp(page);
  await importCsv(page, STATEMENT);
  await findPaydirect(page);

  await page.getByRole("button", { name: "Select all 120 that match" }).click();
  await page
    .getByLabel(/^Pick Paydirect\*tickets/i)
    .first()
    .uncheck();
  await expect(bar(page)).toContainText("119 transactions picked");
  await bar(page).getByLabel("Do this for new ones that say “paydirect” too").check();
  await expect(bar(page)).toContainText("119 transactions picked");
  await newCategory(page, "Gambling", "Add and continue");

  const dialog = page.getByRole("dialog", { name: "Sort these by themselves" });
  await expect(dialog.getByText("120 matches")).toBeVisible();
  await expect(dialog.getByRole("checkbox", { checked: false })).toHaveCount(1);
  await expect(dialog.getByLabel("Count it as").locator("option:checked")).toHaveText("Gambling");
  await checkLooks(page);
  await dialog.getByRole("button", { name: "Save rule" }).click();
  await expect(page.getByText("119 transactions sorted")).toBeVisible();

  // Changing one by hand leaves the others alone.
  const lucky = page.getByLabel(/^Category for Paydirect\*lucky/i).first();
  await lucky.selectOption({ label: "Gifts and donations" });
  await expect(page.getByText("the rest still follow your rule")).toBeVisible();

  // New ones follow by themselves.
  await importCsv(page, `Date,Description,Amount\n2026-07-01,PAYDIRECT*BRAND NEW,-5.00\n`);
  await page.goto("/spending?search=paydirect");
  await expect(page.getByLabel(/^Category for .*Brand New/i).locator("option:checked")).toHaveText(
    "Gambling",
  );
  await expect(lucky.locator("option:checked")).toHaveText("Gifts and donations");
  await page.goto("/spending?search=paydirect&category=uncategorized");
  await expect(page.getByText(/^1 transaction:/)).toBeVisible();
});

test("a filter change lets go of what was picked", async ({ page }) => {
  await signUp(page);
  await importCsv(page, STATEMENT);
  await findPaydirect(page);
  await page.getByLabel("Select all on this page").check();
  await page.getByRole("button", { name: "Older" }).click();
  await expect(page.getByText("Page 2 of 3")).toBeVisible();
  await expect(bar(page)).toContainText("50 transactions picked");
  await page.getByLabel("Search").fill("lucky");
  await expect(page.getByText(/^30 transactions/)).toBeVisible();
  await expect(bar(page)).toBeHidden();
});

test("the second change to a shop asks before it takes the others along", async ({ page }) => {
  await signUp(page);
  await importCsv(page, STATEMENT);
  await page.goto("/spending?search=river");
  const rows = page.getByLabel(/^Category for Paydirect/);
  await rows.first().selectOption("entertainment");
  await expect(page.getByText("30 purchases from this shop now count as Fun")).toBeVisible();
  await rows.nth(1).selectOption("giving");
  await expect(page.getByText("Just this one.")).toBeVisible();
  await expect(rows.nth(2)).toHaveValue("entertainment");
  await page.getByRole("button", { name: "Do the same for the other 28" }).click();
  await expect(rows.nth(2)).toHaveValue("giving");
  await expect(rows.first()).toHaveValue("entertainment");

  // Everything means everything, but we say so when that includes their own choices.
  await page.getByLabel("Select all 30").check();
  await bar(page).getByLabel("Category for everything you picked").selectOption("shopping");
  await bar(page).getByRole("button", { name: "Assign" }).click();
  await expect(
    page.getByText("30 transactions now count as Shopping, including 2 you set yourself."),
  ).toBeVisible();
});

test("sort the rest takes many shops at once, by keyboard too", async ({ page }) => {
  await signUp(page);
  await importCsv(
    page,
    `Date,Description,Amount
2026-03-01,KESTREL & CO,-10.00
2026-03-02,KESTREL & CO,-12.00
2026-03-03,KESTREL ANNEX,-20.00
2026-03-04,LUMEN STUDIO,-99.00
`,
  );
  await page.goto("/sort");
  await page.getByLabel("Search these shops").fill("kestrel");
  await expect(page.getByText("2 of 3 shops left")).toBeVisible();
  await page.getByLabel("Select all 2").focus();
  await page.keyboard.press("Space");
  await expect(bar(page)).toContainText("2 shops picked");
  await checkLooks(page);
  await bar(page).getByLabel("Category for everything you picked").selectOption("shopping");
  await bar(page).getByRole("button", { name: "Assign" }).press("Enter");
  await expect(page.getByText("2 shops (3 purchases) now count as Shopping.")).toBeVisible();
  await expect(page.getByText("1 shop left")).toBeVisible();
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByText("3 shops left")).toBeVisible();
});

test("rules can be added, changed and deleted in settings", async ({ page }) => {
  await signUp(page);
  await importCsv(page, STATEMENT);
  await page.goto("/settings");
  const panel = page.getByRole("region", { name: "Your sorting rules" });
  await panel.getByRole("button", { name: "Add a rule" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("When it says").fill("paydirect");
  await dialog.getByLabel("Count it as").selectOption("entertainment");
  await dialog.getByLabel("Unless it also says (optional)").fill("tickets");
  await expect(dialog.getByText("90 matches")).toBeVisible();
  await dialog.getByRole("button", { name: "Save rule" }).click();
  await expect(panel.getByRole("heading", { name: "“paydirect” is Fun" })).toBeVisible();
  await expect(panel).toContainText("Unless it says “tickets”. 90 matches");
  await checkLooks(page);

  await panel.getByRole("button", { name: "Edit the rule for paydirect" }).click();
  await dialog.getByLabel("Unless it also says (optional)").fill("");
  await expect(dialog.getByText("120 matches")).toBeVisible();
  await dialog.getByRole("button", { name: "Save rule" }).click();
  await panel.getByRole("link", { name: "See the 120 matches for paydirect" }).click();
  await expect(page.getByText(/^120 transactions/)).toBeVisible();

  await page.goto("/settings");
  await panel.getByRole("button", { name: "Delete the rule for paydirect" }).click();
  await panel.getByRole("button", { name: "Delete rule" }).click();
  await expect(panel.getByRole("heading", { name: /paydirect/ })).toHaveCount(0);
  await page.goto("/spending?search=paydirect&category=uncategorized");
  await expect(page.getByText(/^120 transactions/)).toBeVisible();
});

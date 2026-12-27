import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoSidewaysScroll, startDemo, turnOnAi } from "./helpers";

test("lessons can be found, read and followed to the next one", async ({ page }) => {
  await startDemo(page);
  await page.goto("/learn");
  await page.getByRole("main").getByRole("link", { name: /^FHSA/ }).click();
  await expect(page).toHaveURL(/\/learn\/fhsa$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("FHSA");
  await expect(page.getByRole("heading", { name: "Smart moves" })).toBeVisible();
  await expect(page.getByRole("link", { name: /CRA: First Home Savings Account/ })).toHaveAttribute(
    "href",
    /^https:\/\/www\.canada\.ca\//,
  );
  await page.getByRole("link", { name: "Next: RRSP" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("RRSP");
});

test("the chat answers, flags what is unchecked, and is kept between lessons", async ({ page }) => {
  await startDemo(page);
  await turnOnAi(page);
  await page.goto("/learn");
  await page.getByLabel("Your money question").fill("What is the TFSA limit?");
  await page.getByRole("button", { name: "Send" }).click();
  const chat = page.getByRole("log", { name: "Chat" });
  await expect(chat).toContainText("TFSA room for 2027 is $7,500.");
  await expect(chat).toContainText("Double-check $123.45");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  await chat.getByRole("link", { name: "Lesson: TFSA" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("TFSA");
  await expect(chat).toContainText("What is the TFSA limit?");

  await page.getByLabel("Your money question").fill("Can I afford a new bike?");
  await page.getByRole("button", { name: "Send" }).click();
  await chat.getByRole("link", { name: "Take it to Ask Affordly" }).click();
  await expect(page.getByRole("textbox")).toHaveValue("Can I afford a new bike?");
});

test("a failed question can be tried again", async ({ page }) => {
  await startDemo(page);
  await turnOnAi(page);
  await page.route("**/api/learn/chat", (route) => route.abort(), { times: 1 });
  await page.goto("/learn/mortgages");
  await page.getByRole("button", { name: /^What is the difference between term/ }).click();
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("log")).toContainText("This is a test answer.");
});

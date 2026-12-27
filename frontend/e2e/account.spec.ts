import { expect, test } from "@playwright/test";
import { signUp, startDemo } from "./helpers";

test("the demo shows a useful insight straight away", async ({ page }) => {
  await startDemo(page);
  await expect(page.getByRole("region", { name: "Safe to spend" })).toContainText(
    "Until payday on",
  );
  await expect(page.getByRole("region", { name: /^Where it went/ })).toContainText("Groceries");
  await expect(page.getByRole("region", { name: "Bills in the next 30 days" })).toContainText(
    "Netflix",
  );
  await expect(page.getByRole("region", { name: "What you kept lately" })).toContainText("kept");
});

test("signed-out visitors are sent to log in", async ({ page }) => {
  await page.goto("/overview");
  await expect(page).toHaveURL("/login");
});

test("a wrong password gets a clear message", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill("nobody@example.com");
  await page.getByLabel("Password").fill("not the password");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("alert").first()).toContainText("do not match");
});

test("a new user sees where to start", async ({ page }) => {
  await signUp(page);
  await page.goto("/overview");
  await expect(page.getByRole("main").getByRole("link", { name: "Import files" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Welcome to Affordly" })).toBeVisible();
});

test("the server sends a strict security policy and no browser errors appear", async ({ page }) => {
  const errors: string[] = [];
  page.on("console", (message) => message.type() === "error" && errors.push(message.text()));
  page.on("pageerror", (error) => errors.push(error.message));
  const response = await page.goto("/");
  expect(response?.headers()["content-security-policy"]).toContain("'strict-dynamic'");
  await startDemo(page);
  expect(errors).toEqual([]);
});

test("the demo gets warnings and next steps from its own numbers", async ({ page }) => {
  await startDemo(page);
  await expect(page.getByRole("region", { name: "Watch out for" })).toContainText("Netflix");
  const next = page.getByRole("region", { name: "Next steps" });
  await expect(next.getByText("goes to things that give you little back")).toBeVisible();
  await next.getByRole("link", { name: "Sort them now" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Sort the rest" })).toBeVisible();
});

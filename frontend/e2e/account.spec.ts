import { expect, test } from "@playwright/test";
import { signUp, startDemo } from "./helpers";

test("the demo shows a useful insight straight away", async ({ page }) => {
  await startDemo(page);
  await expect(page.getByText("Went up by $2.00")).toBeVisible();
  await expect(page.getByRole("rowheader", { name: "Groceries" })).toBeVisible();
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
  await expect(page.getByRole("link", { name: "Import a statement" }).last()).toBeVisible();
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

test("the demo gets three tips from its own numbers", async ({ page }) => {
  await startDemo(page);
  const tips = page.getByRole("region", { name: "Worth a look" });
  await expect(tips.getByText("Bank fees and interest cost you about")).toBeVisible();
  await expect(tips.getByRole("listitem")).toHaveCount(3);
});

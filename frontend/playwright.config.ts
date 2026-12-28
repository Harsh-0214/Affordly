import { defineConfig, devices } from "@playwright/test";

const DATABASE_URL =
  process.env.E2E_DATABASE_URL ??
  "postgresql+asyncpg://affordly:affordly@localhost:5432/affordly_e2e";
const WEB_PORT = Number(process.env.E2E_WEB_PORT ?? 3100);
const API_PORT = Number(process.env.E2E_API_PORT ?? 8100);

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { baseURL: `http://localhost:${WEB_PORT}`, trace: "retain-on-failure" },
  projects: [
    { name: "phone", use: { ...devices["Pixel 7"], viewport: { width: 375, height: 812 } } },
    {
      name: "desktop",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } },
    },
  ],
  webServer: [
    {
      command: `uv run alembic upgrade head && uv run uvicorn --factory affordly.main:create_app --port ${API_PORT} --no-access-log`,
      cwd: "../backend",
      url: `http://localhost:${API_PORT}/api/health`,
      env: {
        ENVIRONMENT: "test",
        DATABASE_URL,
        APP_ORIGIN: `http://localhost:${WEB_PORT}`,
        COOKIE_SECURE: "false",
        RATE_LIMITS_ENABLED: "false",
        AI_MODE: "fake",
        PRICE_MODE: "fake",
      },
    },
    {
      command: `npm run start -- --port ${WEB_PORT}`,
      url: `http://localhost:${WEB_PORT}`,
      env: { API_URL: `http://localhost:${API_PORT}` },
    },
  ],
});

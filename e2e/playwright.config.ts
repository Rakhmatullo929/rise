import { defineConfig, devices } from "@playwright/test";

/**
 * Сквозные тесты идут против запущенного стека (docker compose): сайт, API, воркер.
 * Перед запуском: seed_demo и create_test_buyer — см. README, раздел «Проверки».
 */
export default defineConfig({
  testDir: "./tests",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: process.env.CI ? [["github"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    locale: "ru-RU",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] }, testMatch: /a11y|purchase/ },
    // Движки Safari и Firefox: путь покупки и примерка. В CI — только Chromium, остальное запускается вручную.
    { name: "iphone", use: { ...devices["iPhone 15"] }, testMatch: /purchase|tryon/ },
    { name: "firefox", use: { ...devices["Desktop Firefox"] }, testMatch: /purchase|tryon/ },
    { name: "safari", use: { ...devices["Desktop Safari"] }, testMatch: /purchase|tryon/ },
  ],
});

import { defineConfig, devices } from "@playwright/test";

const PORT = 3123;
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  fullyParallel: true,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { baseURL: `http://localhost:${PORT}`, trace: "on-first-retry" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: `pnpm exec next start --port ${PORT}`,
    url: `http://localhost:${PORT}`,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
    // Isolate test leads/mail from the real .data/ so the form test can assert storage without
    // polluting it. The directory is created fresh under the OS temp dir.
    env: { TROVE_DATA_DIR: process.env.PLAYWRIGHT_DATA_DIR || "" },
  },
});

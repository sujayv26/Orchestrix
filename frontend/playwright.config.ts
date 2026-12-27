import { defineConfig } from "@playwright/test";

const browsers = ["chromium", "firefox", "webkit"] as const;
const production = process.env.ORCHESTRIX_E2E_PRODUCTION === "1";

export default defineConfig({
  testDir: "./e2e",
  testMatch: "**/*.pw.ts",
  outputDir: "./test-results/playwright",
  forbidOnly: Boolean(process.env.CI),
  workers: process.env.CI ? 1 : undefined,
  reporter: [["list"], ["html", { outputFolder: "./test-results/html", open: "never" }]],
  projects: browsers.map((browserName) => ({ name: browserName, use: { browserName } })),
  use: {
    baseURL: "http://127.0.0.1:5178",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  webServer: {
    command: [
      "node node_modules/vite/bin/vite.js",
      production ? "preview" : "",
      "--host 127.0.0.1 --strictPort --port 5178",
    ].join(" "),
    url: "http://127.0.0.1:5178",
  },
});

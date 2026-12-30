import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:4173",
    trace: "off",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command:
        "sh -c 'cd .. && rm -f data/playwright_e2e.db && DATABASE_URL=sqlite:///data/playwright_e2e.db GEMINI_API_KEY= CORS_ORIGINS=http://127.0.0.1:4173,http://localhost:4173 .venv/bin/uvicorn backend.api:app --host 127.0.0.1 --port 8011'",
      url: "http://127.0.0.1:8011/health",
      reuseExistingServer: false,
      timeout: 30_000,
    },
    {
      command: "VITE_API_BASE_URL=http://127.0.0.1:8011 npm run dev -- --port 4173 --strictPort",
      url: "http://127.0.0.1:4173",
      reuseExistingServer: false,
      timeout: 30_000,
    },
  ],
});

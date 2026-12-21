import { defineConfig } from "@playwright/test";

const pythonBin = process.env.PYTHON || "../../.venv/bin/python";

export default defineConfig({
  testDir: ".",
  timeout: 45_000,
  retries: 0,
  use: {
    baseURL: "http://127.0.0.1:5201",
    viewport: { width: 1440, height: 900 },
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: `${pythonBin} start_backend.py`,
      url: "http://127.0.0.1:8101/api/health",
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
    {
      command: "npm run dev -- --host 127.0.0.1 --port 5201",
      cwd: "../../frontend",
      url: "http://127.0.0.1:5201",
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
  ],
});

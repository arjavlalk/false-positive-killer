import { defineConfig } from "@playwright/test";
import os from "node:os";
import path from "node:path";

const repoRoot = path.resolve(__dirname, "../..");
const isWin = process.platform === "win32";
const venvPython = path.join(
  repoRoot,
  ".venv",
  isWin ? "Scripts" : "bin",
  isWin ? "python.exe" : "python"
);

const apiPort = process.env.E2E_API_PORT || "8010";
const webPort = process.env.E2E_WEB_PORT || "3010";
const apiUrl = `http://127.0.0.1:${apiPort}`;
const webUrl = `http://127.0.0.1:${webPort}`;

export default defineConfig({
  testDir: "./tests",
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  use: {
    baseURL: webUrl,
    trace: "on-first-retry",
  },
  webServer: [
    {
      command: `"${venvPython}" -m uvicorn fpk_api.main:app --host 127.0.0.1 --port ${apiPort}`,
      cwd: path.join(repoRoot, "apps", "api"),
      url: `${apiUrl}/api/v1/health`,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
      env: {
        ...process.env,
        FPK_DATABASE_URL: `sqlite:///${path.join(os.tmpdir(), `fpk-e2e-${Date.now()}.db`).replace(/\\/g, "/")}`,
        FPK_CORS_ORIGINS: webUrl,
        FPK_RATE_LIMIT_PER_MINUTE: "600",
        FPK_BENCHMARK_DIR: path.join(repoRoot, "examples", "benchmarks"),
        FPK_WORKSPACE_ROOT: path.join(repoRoot, "examples", "benchmarks"),
      },
    },
    {
      command: `npm run dev -- --port ${webPort}`,
      cwd: path.join(repoRoot, "apps", "web"),
      url: webUrl,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
      env: {
        ...process.env,
        NEXT_PUBLIC_API_URL: apiUrl,
        AUTH_SECRET:
          process.env.AUTH_SECRET || "e2e-test-session-secret-not-for-prod",
        GOOGLE_CLIENT_ID: "",
        GOOGLE_CLIENT_SECRET: "",
      },
    },
  ],
});

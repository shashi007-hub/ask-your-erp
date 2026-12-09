import { defineConfig, devices } from '@playwright/test';

/**
 * E2E against the running docker compose stack (`make e2e` starts it with LLM_PROVIDER=stub).
 * Main flows only — see docs/08-testing.md.
 */
export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  retries: process.env['CI'] ? 1 : 0,
  reporter: process.env['CI'] ? 'github' : 'list',
  use: {
    baseURL: process.env['E2E_BASE_URL'] ?? 'http://localhost:4200',
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
});

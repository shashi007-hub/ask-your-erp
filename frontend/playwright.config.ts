import { defineConfig, devices } from '@playwright/test';

/**
 * E2E against the running docker compose stack (`make e2e` starts it with LLM_PROVIDER=stub).
 * Main flows only — see docs/08-testing.md.
 */
export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 2, // the server runs at most MAX_CONCURRENT_QUESTIONS (4) at once
  retries: process.env['CI'] ? 1 : 0,
  reporter: process.env['CI'] ? 'github' : 'list',
  use: {
    // Ends in a slash; the specs open './ask', so they also work when the app lives under a path.
    baseURL: `${(process.env['E2E_BASE_URL'] ?? 'http://localhost:4200').replace(/\/$/, '')}/`,
    // A local trial of docker-compose.prod.yml uses Caddy's own certificate.
    ignoreHTTPSErrors: (process.env['E2E_BASE_URL'] ?? '').startsWith('https://localhost'),
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
});

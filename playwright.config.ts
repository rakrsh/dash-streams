import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests/e2e',
  timeout: 60_000,
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  reporter: [['list']],
  use: {
    baseURL: 'http://127.0.0.1:8050',
    headless: true,
  },
  webServer: {
    command: 'uv run python examples/app_integration_demo.py',
    url: 'http://127.0.0.1:8050',
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});

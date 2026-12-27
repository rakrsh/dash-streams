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
  webServer: [
    {
      command: 'uv run python examples/app_integration_demo.py',
      url: 'http://127.0.0.1:8050',
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      command: 'uv run python examples/app_streams_demo.py',
      url: 'http://127.0.0.1:8054',
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      command: 'uv run python examples/app_downloader_demo.py',
      url: 'http://127.0.0.1:8053',
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      command: 'uv run python examples/app_echartsx_demo.py',
      url: 'http://127.0.0.1:8052',
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      command: 'uv run python examples/app_openlayers_demo.py',
      url: 'http://127.0.0.1:8051',
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      command: 'uv run python examples/app.py',
      url: 'http://127.0.0.1:8055',
      env: { WEATHER_PORT: '8055', WEATHER_DEBUG: 'false' },
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
  ],
});

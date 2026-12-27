import { expect, test } from '@playwright/test';

test('loads telemetry, file, and download demo', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('Performance overview')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Download report' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Export' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Native file' })).toBeVisible();
});

test('integration demo registers one downloader output callback', async ({ page }) => {
  const errors: string[] = [];
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text());
  });
  page.on('pageerror', (error) => errors.push(error.message));

  await page.goto('http://127.0.0.1:8050/');
  await expect(page.getByRole('button', { name: 'Download report' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Export' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Native file' })).toBeVisible();
  await page.waitForTimeout(1_000);

  expect(errors.join('\n')).not.toContain('already in use');
});

test('telemetry SSE endpoints remain reachable', async ({ request }) => {
  const metrics = await request.get('/telemetry/metrics');
  expect(metrics.ok()).toBeTruthy();
  expect(metrics.headers()['content-type']).toContain('text/event-stream');

  const traces = await request.get('/telemetry/traces');
  expect(traces.ok()).toBeTruthy();
  expect(traces.headers()['content-type']).toContain('text/event-stream');
});

test('file range and downloader descriptors cover edge statuses', async ({ request }) => {
  const full = await request.get('/stream/file');
  expect(full.status()).toBe(200);

  const validRange = await request.get('/stream/file', {
    headers: { Range: 'bytes=0-99' },
  });
  expect(validRange.status()).toBe(206);
  expect(validRange.headers()['content-range']).toContain('/524288');

  const invalidRange = await request.get('/stream/file', {
    headers: { Range: 'bytes=bad' },
  });
  expect(invalidRange.status()).toBe(416);

  for (const route of ['/downloads/report', '/downloads/generator', '/downloads/native']) {
    const response = await request.get(route);
    expect(response.ok()).toBeTruthy();
    const descriptor = await response.json();
    expect(descriptor.url).toContain('/_dash_downloader/');
    expect(descriptor.filename).toBeTruthy();
    expect(descriptor.request_id).toBeTruthy();
  }
});

test('standalone streams bench exposes fault scenarios', async ({ request }) => {
  for (const route of ['/stream/logs', '/stream/firehose', '/stream/malformed', '/stream/disconnect']) {
    const response = await request.get(`http://127.0.0.1:8054${route}`);
    expect(response.status()).toBe(200);
  }
});

test('streams bench does not call hooks from a duplicate React instance', async ({ page }) => {
  const errors: string[] = [];
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text());
  });
  page.on('pageerror', (error) => errors.push(error.message));

  await page.goto('http://127.0.0.1:8054/');
  await expect(page.getByText('● streaming').or(page.getByText(/● (connecting|streaming)/)))
    .toBeVisible({ timeout: 15_000 });
  await page.waitForTimeout(1_000);

  expect(errors.join('\n')).not.toContain('Invalid hook call');
  expect(errors.join('\n')).not.toContain('Cannot read properties of null');
});

test('WebSocket transport reconnects after an unexpected close', async ({ page }) => {
  await page.addInitScript(() => {
    class MockWebSocket {
      static OPEN = 1;
      readyState = 0;
      onopen: (() => void) | null = null;
      onclose: (() => void) | null = null;
      onerror: (() => void) | null = null;
      onmessage: ((event: MessageEvent) => void) | null = null;
      sent: string[] = [];
      closeCalls = 0;
      static instances: MockWebSocket[] = [];

      constructor(public url: string) {
        MockWebSocket.instances.push(this);
        setTimeout(() => {
          this.readyState = MockWebSocket.OPEN;
          this.onopen?.();
        }, 5);
      }

      send(payload: string) {
        this.sent.push(payload);
      }

      close() {
        this.closeCalls += 1;
        this.readyState = 3;
        this.onclose?.();
      }
    }

    (window as unknown as { MockWebSocket: typeof MockWebSocket }).MockWebSocket = MockWebSocket;
    (window as unknown as { WebSocket: typeof MockWebSocket }).WebSocket = MockWebSocket;
  });

  await page.goto('http://127.0.0.1:8054/');
  const result = await page.evaluate(async () => {
    const bundle = (
      window as unknown as {
        dash_streams?: {
          WebSocketTransport: new () => {
            connect: (
              config: Record<string, unknown>,
              handlers: {
                onChunk: (chunk: string, cursor?: string) => void;
                onStatus: (status: string, error?: string) => void;
              },
            ) => void;
            close: () => void;
            sendControl: (control: Record<string, unknown>) => boolean;
          };
        };
      }
    ).dash_streams;
    if (!bundle) throw new Error('dash_streams bundle is unavailable');

    const transport = new bundle.WebSocketTransport();
    const statuses: string[] = [];
    transport.connect(
      {
        url: 'ws://localhost/events',
        lastCursor: '41',
        initialBackoffMs: 5,
        maxBackoffMs: 20,
        maxRetries: 2,
      },
      {
        onChunk: () => undefined,
        onStatus: (status) => statuses.push(status),
      },
    );

    await new Promise((resolve) => setTimeout(resolve, 20));
    const mockWebSocket = (
      window as unknown as {
        MockWebSocket: {
          instances: Array<{ onclose: (() => void) | null }>;
        };
      }
    ).MockWebSocket;
    mockWebSocket.instances[0].onclose?.();
    await new Promise((resolve) => setTimeout(resolve, 30));
    transport.close();
    await new Promise((resolve) => setTimeout(resolve, 20));
    return statuses;
  });

  expect(result).toEqual(expect.arrayContaining([
    'connecting',
    'streaming',
    'reconnecting',
    'closed',
  ]));
});

test('standalone downloader bench exposes download edge routes', async ({ request }) => {
  for (const route of ['/download/small', '/download/large', '/download/unicode-name', '/download/empty']) {
    const response = await request.get(`http://127.0.0.1:8053${route}`);
    expect(response.status()).toBe(200);
  }
  const error = await request.get('http://127.0.0.1:8053/download/error-500');
  expect(error.status()).toBe(500);
});

test('ecosystem benches render headings', async ({ page }) => {
  await page.goto('http://127.0.0.1:8052/');
  await expect(page.getByRole('heading', { name: /dash-echartsx/i })).toBeVisible();

  await page.goto('http://127.0.0.1:8051/');
  await expect(page.getByRole('heading', { name: /dash-openlayers/i })).toBeVisible();
});

test('weather observatory loads and exposes exports and SSE', async ({ page, request }) => {
  await page.goto('http://127.0.0.1:8055/');
  await expect(page.getByRole('heading', { name: 'Weather Telemetry Observatory' })).toBeVisible();
  await expect(page.locator('#weather-theme-select')).toBeVisible();
  await page.locator('#weather-theme-select').click();
  await page.getByText('Light', { exact: true }).click();
  await expect
    .poll(() => page.evaluate(() => document.documentElement.dataset.theme))
    .toBe('light');
  await expect(page.locator('#weather-app')).toContainClass('weather-theme-light');
  await expect(page.locator('#weather-stream-stats').getByText(/frames/)).toBeVisible({
    timeout: 15_000,
  });
  await expect(page.locator('#weather-stream-status')).toHaveText(/streaming|closed/i);

  await page.locator('#stream-mode-select').click();
  await page.getByText('Firehose', { exact: true }).click();
  await expect(page.locator('#weather-stream-status')).toHaveText(/streaming|closed/i, {
    timeout: 15_000,
  });
  await expect(page.locator('#weather-stream-stats').getByText(/500 buffered/)).toBeVisible({
    timeout: 15_000,
  });
  await expect(page.locator('#weather-stream-stats').getByText(/frames/).first()).toBeVisible();
  await expect(page.locator('#weather-stream-stats').getByText(/dropped/)).toBeVisible();

  const firehosePanel = await page.locator('.stream-panel').boundingBox();
  const firehoseContainer = await page.locator('.weather-log-stream').boundingBox();
  expect(firehosePanel).not.toBeNull();
  expect(firehoseContainer).not.toBeNull();
  expect(firehoseContainer!.height).toBeGreaterThan(200);
  expect(firehoseContainer!.x).toBeGreaterThanOrEqual(firehosePanel!.x);
  expect(firehoseContainer!.x + firehoseContainer!.width).toBeLessThanOrEqual(
    firehosePanel!.x + firehosePanel!.width,
  );

  await page.locator('#stream-mode-select').click();
  await page.getByText('Normal SSE', { exact: true }).click();

  await expect(page.getByRole('button', { name: /Scroll: (following|paused)/ })).toBeVisible();

  await page.locator('#stream-mode-select').click();
  await page.getByText('Disconnect', { exact: true }).click();
  await expect(page.locator('#weather-stream-status')).toHaveText('closed', {
    timeout: 15_000,
  });
  await expect(page.getByRole('button', { name: 'Scroll: closed' })).toBeDisabled();
  await expect(page.getByText('Following', { exact: true })).not.toBeVisible();

  await page.locator('#stream-mode-select').click();
  await page.getByText('Normal SSE', { exact: true }).click();
  await expect(page.locator('#weather-stream-status')).toHaveText(/streaming|reconnecting/i, {
    timeout: 15_000,
  });
  await expect(page.getByRole('button', { name: /Scroll: following|Scroll: paused/ })).toBeEnabled();

  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator('.stream-panel').scrollIntoViewIfNeeded();
  const mobilePanel = await page.locator('.stream-panel').boundingBox();
  const mobileStream = await page.locator('.weather-log-stream').boundingBox();
  expect(mobilePanel).not.toBeNull();
  expect(mobileStream).not.toBeNull();
  expect(mobilePanel!.x).toBeGreaterThanOrEqual(0);
  expect(mobilePanel!.x + mobilePanel!.width).toBeLessThanOrEqual(390);
  expect(mobileStream!.x).toBeGreaterThanOrEqual(mobilePanel!.x);
  expect(mobileStream!.x + mobileStream!.width).toBeLessThanOrEqual(
    mobilePanel!.x + mobilePanel!.width,
  );

  const csv = await request.get('http://127.0.0.1:8055/api/weather/export.csv?station=pune&days=1');
  expect(csv.status()).toBe(200);

  const sse = await request.get(
    'http://127.0.0.1:8055/stream/weather?station=pune&mode=malformed',
  );
  expect(sse.status()).toBe(200);
});

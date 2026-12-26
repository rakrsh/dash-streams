import { expect, test } from '@playwright/test';

test('loads telemetry, file, and download demo', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'dash-streams telemetry and download scenarios' }))
    .toBeVisible();
  await expect(page.getByRole('button', { name: 'Download report' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Download generated CSV' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Download native archive' })).toBeVisible();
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

import { afterEach, describe, expect, it, vi } from 'vitest';
import { FetchSseTransport } from '../src/lib/transports/fetchSse';

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('FetchSseTransport', () => {
  it('sends Last-Event-ID and emits streaming chunks', async () => {
    let release: () => void = () => {};
    const reader = {
      read: vi.fn()
        .mockResolvedValueOnce({
          done: false,
          value: new TextEncoder().encode('id: 42\ndata: hello\n\n'),
        })
        .mockImplementationOnce(() => new Promise((resolve) => {
          release = () => resolve({ done: true, value: undefined });
        })),
    };

    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      body: { getReader: () => reader },
      status: 200,
    });
    vi.stubGlobal('fetch', fetchMock);

    const transport = new FetchSseTransport();
    const chunks: string[] = [];
    const statuses: string[] = [];

    transport.connect(
      { url: '/logs', lastCursor: '41' },
      {
        onChunk: (chunk) => chunks.push(chunk),
        onStatus: (status) => statuses.push(status),
      },
    );

    await vi.waitFor(() => expect(chunks).toEqual(['hello']));
    release();
    await vi.waitFor(() => expect(statuses).toContain('streaming'));

    transport.close();
    expect(fetchMock).toHaveBeenCalledWith(
      '/logs',
      expect.objectContaining({
        headers: expect.objectContaining({
          'Last-Event-ID': '41',
          Accept: 'text/event-stream',
        }),
      }),
    );
  });

  it('enters error for fatal 404 responses', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: false,
      status: 404,
      body: null,
    }));

    const transport = new FetchSseTransport();
    const statuses: Array<{ status: string; error?: string }> = [];

    transport.connect(
      { url: '/missing', maxRetries: 3 },
      {
        onChunk: () => undefined,
        onStatus: (status, error) => statuses.push({ status, error }),
      },
    );

    await vi.waitFor(() => {
      expect(statuses).toContainEqual({ status: 'error', error: 'HTTP 404' });
    });
  });
});

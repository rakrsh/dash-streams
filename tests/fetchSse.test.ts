import { afterEach, describe, expect, it, vi } from 'vitest';
import { FetchSseTransport } from '../src/lib/transports/fetchSse';
import { NdjsonCodec } from '../src/lib/codecs/ndjson';

afterEach(() => {
  vi.useRealTimers();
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

  it('closes instead of reconnecting when closeOnDone is enabled', async () => {
    const reader = {
      read: vi.fn()
        .mockResolvedValueOnce({
          done: false,
          value: new TextEncoder().encode('data: finite\n\n'),
        })
        .mockResolvedValueOnce({ done: true, value: undefined }),
    };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      body: { getReader: () => reader },
      status: 200,
    }));

    const transport = new FetchSseTransport();
    const chunks: string[] = [];
    const statuses: string[] = [];
    transport.connect(
      { url: '/finite', closeOnDone: true, maxRetries: 3 },
      {
        onChunk: (chunk) => chunks.push(chunk),
        onStatus: (status) => statuses.push(status),
      },
    );

    await vi.waitFor(() => expect(statuses).toContain('closed'));
    expect(chunks).toEqual(['finite']);
  });

  it('waits for a complete frame before emitting a split data line', async () => {
    const reader = {
      read: vi.fn()
        .mockResolvedValueOnce({
          done: false,
          value: new TextEncoder().encode('id: 7\ndata: {"seq":7'),
        })
        .mockResolvedValueOnce({
          done: false,
          value: new TextEncoder().encode('}\n\n'),
        })
        .mockResolvedValueOnce({ done: true, value: undefined }),
    };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      body: { getReader: () => reader },
      status: 200,
    }));

    const transport = new FetchSseTransport();
    const chunks: Array<{ chunk: string; cursor?: string }> = [];
    transport.connect(
      { url: '/partial', closeOnDone: true },
      {
        onChunk: (chunk, cursor) => chunks.push({ chunk, cursor }),
        onStatus: () => undefined,
      },
    );

    await vi.waitFor(() => expect(chunks).toHaveLength(1));
    expect(chunks[0]).toEqual({ chunk: '{"seq":7}', cursor: '7' });
  });

  it('reconnects, resumes from Last-Event-ID, and restores streaming', async () => {
    vi.useFakeTimers();
    vi.stubGlobal('fetch', vi.fn()
      .mockRejectedValueOnce(new Error('network disconnected'))
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        body: {
          getReader: () => ({
            read: vi.fn()
              .mockResolvedValueOnce({
                done: false,
                value: new TextEncoder().encode('id: 42\ndata: resumed\n\n'),
              })
              .mockResolvedValueOnce({ done: true, value: undefined }),
          }),
        },
      }));

    const transport = new FetchSseTransport();
    const chunks: Array<{ chunk: string; cursor?: string }> = [];
    const statuses: string[] = [];
    transport.connect(
      {
        url: '/logs',
        lastCursor: '41',
        initialBackoffMs: 10,
        maxBackoffMs: 100,
        maxRetries: 3,
        closeOnDone: true,
      },
      {
        onChunk: (chunk, cursor) => chunks.push({ chunk, cursor }),
        onStatus: (status) => statuses.push(status),
      },
    );

    await vi.advanceTimersByTimeAsync(10);
    await vi.waitFor(() => expect(statuses).toContain('closed'));

    const fetchMock = vi.mocked(fetch);
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls[1]?.[1]).toEqual(expect.objectContaining({
      headers: expect.objectContaining({ 'Last-Event-ID': '41' }),
    }));
    expect(chunks).toEqual([{ chunk: 'resumed', cursor: '42' }]);
    expect(statuses).toEqual(expect.arrayContaining(['connecting', 'reconnecting', 'streaming', 'closed']));
    vi.useRealTimers();
  });

  it('stops after the configured maximum retries', async () => {
    vi.useFakeTimers();
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network unavailable')));

    const transport = new FetchSseTransport();
    const statuses: Array<{ status: string; error?: string }> = [];
    transport.connect(
      {
        url: '/logs',
        initialBackoffMs: 10,
        maxBackoffMs: 20,
        maxRetries: 2,
      },
      {
        onChunk: () => undefined,
        onStatus: (status, error) => statuses.push({ status, error }),
      },
    );

    await vi.advanceTimersByTimeAsync(10);
    await vi.advanceTimersByTimeAsync(20);
    await vi.advanceTimersByTimeAsync(20);

    expect(statuses.at(-1)).toEqual({
      status: 'error',
      error: 'network unavailable',
    });
    expect(statuses.filter((entry) => entry.status === 'reconnecting')).toHaveLength(2);
    vi.useRealTimers();
  });

  it('quarantines malformed NDJSON frames while reconnecting', async () => {
    vi.useFakeTimers();
    vi.stubGlobal('fetch', vi.fn()
      .mockRejectedValueOnce(new Error('network disconnected'))
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        body: {
          getReader: () => ({
            read: vi.fn()
              .mockResolvedValueOnce({
                done: false,
                value: new TextEncoder().encode(
                  'id: 42\ndata: {bad\n\nid: 43\ndata: {"ok":true}\n\n',
                ),
              })
              .mockResolvedValueOnce({ done: true, value: undefined }),
          }),
        },
      }));

    const transport = new FetchSseTransport();
    const codec = new NdjsonCodec();
    const payloads: unknown[] = [];
    transport.connect(
      {
        url: '/logs',
        lastCursor: '41',
        initialBackoffMs: 10,
        maxRetries: 2,
        closeOnDone: true,
      },
      {
        onChunk: (chunk) => {
          for (const envelope of codec.decode(chunk + '\n')) {
            payloads.push(envelope.payload);
          }
        },
        onStatus: () => undefined,
      },
    );

    await vi.advanceTimersByTimeAsync(10);
    await vi.waitFor(() => expect(codec.parseErrors).toBe(1));
    expect(payloads).toEqual([{ ok: true }]);
    vi.useRealTimers();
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

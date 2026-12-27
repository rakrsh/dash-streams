import { afterEach, describe, expect, it, vi } from 'vitest';
import { CsvCodec } from '../src/lib/codecs/csv';
import { Base64Codec, LengthPrefixedCodec, RawCodec } from '../src/lib/codecs/binary';
import { toMetricEnvelope, toTraceEnvelope } from '../src/lib/codecs/otel';
import { PollingTransport } from '../src/lib/transports/polling';
import { WebSocketTransport } from '../src/lib/transports/webSocket';
import { ArrowIpcCodec, MessagePackCodec } from '../src/lib/codecs/structuredBinary';
import { tableFromArrays, tableToIPC } from 'apache-arrow';
import { fromOtlpJson, fromOtlpTraceJson } from '../src/lib/codecs/otel';
import { FileStreamTransport } from '../src/lib/transports/fileStream';
import { validateFileDownloadDescriptor } from '../src/lib/components/FileDownload.react';

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('structured and binary codecs', () => {
  it('parses split CSV chunks and quoted commas', () => {
    const codec = new CsvCodec();
    expect(codec.decode('name,')).toEqual([]);
    const rows = codec.decode('value\r\n"hello, world",42\r\n');
    expect(rows).toEqual([
      { row: 'name,value', values: ['name', 'value'] },
      { row: 'hello, world,42', values: ['hello, world', '42'] },
    ]);
  });

  it('converts metric and trace payloads to normalized envelopes', () => {
    expect(toMetricEnvelope({ name: 'latency', value: 12, unit: 'ms' })?.kind).toBe('metric');
    expect(toTraceEnvelope({ traceId: 't1', spanId: 's1', name: 'request' })?.kind).toBe('trace');
    expect(toMetricEnvelope({ name: 'missing-value' })).toBeNull();
  });

  it('frames, decodes, and copies raw/base64/binary payloads', () => {
    const raw = new RawCodec();
    const source = new Uint8Array([1, 2, 3]);
    expect(Array.from(raw.decode(source))).toEqual([1, 2, 3]);

    const base64 = new Base64Codec();
    expect(Array.from(base64.decode(base64.encode(source)))).toEqual([1, 2, 3]);

    const codec = new LengthPrefixedCodec();
    const encoded = codec.encode(source);
    expect(codec.decode(encoded.slice(0, 2))).toEqual([]);
    expect(Array.from(codec.decode(encoded.slice(2))[0])).toEqual([1, 2, 3]);
  });

  it('decodes split Arrow IPC frames and MessagePack payloads', () => {
    const table = tableFromArrays({ value: [1, 2] });
    const encoded = tableToIPC(table);
    const split = encoded instanceof Uint8Array
      ? [encoded.slice(0, 20), encoded.slice(20)]
      : [new Uint8Array()];
    expect(new ArrowIpcCodec().decode(split)).toEqual([
      { value: 1 },
      { value: 2 },
    ]);

    const messagePack = new MessagePackCodec();
    const payload = { kind: 'metric', value: 99 };
    expect(messagePack.decode(messagePack.encode(payload))).toEqual(payload);
  });
});

describe('OpenTelemetry and file streaming scenarios', () => {
  it('normalizes OTLP gauge and sum JSON, including string asInt values', () => {
    const metrics = fromOtlpJson({
      resourceMetrics: [{
        scopeMetrics: [{
          metrics: [
            { name: 'latency', gauge: { dataPoints: [{ asDouble: 12.5 }] } },
            { name: 'requests', sum: { dataPoints: [{ asInt: '42', timeUnixNano: '1000000' }] } },
            { name: 'invalid', gauge: { dataPoints: [{ asDouble: 'NaN' }] } },
          ],
        }],
      }],
    });
    expect(metrics.map((item) => item.payload)).toEqual([
      { name: 'latency', value: 12.5, unit: undefined, attributes: undefined },
      { name: 'requests', value: 42, unit: undefined, attributes: undefined },
    ]);
  });

  it('normalizes OTLP traces and skips malformed spans', () => {
    const traces = fromOtlpTraceJson({
      resourceSpans: [{
        scopeSpans: [{
          spans: [
            {
              traceId: 't1',
              spanId: 's1',
              name: 'GET /health',
              startTimeUnixNano: '1000000000',
              endTimeUnixNano: '1500000000',
            },
            { traceId: 'missing-name', spanId: 'bad' },
          ],
        }],
      }],
    });
    expect(traces).toHaveLength(1);
    expect(traces[0].payload.name).toBe('GET /health');
    expect(traces[0].payload.durationMs).toBe(500);
  });

  it('streams file chunks and reports range-aware completion', async () => {
    let bytesRead = 0;
    const reader = {
      read: vi.fn()
        .mockResolvedValueOnce({ done: false, value: new Uint8Array([1, 2, 3]) })
        .mockResolvedValueOnce({ done: false, value: new Uint8Array([4, 5]) })
        .mockResolvedValueOnce({ done: true, value: undefined }),
    };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      body: { getReader: () => reader },
      headers: new Headers({
        'Content-Length': '5',
        'Content-Range': 'bytes 10-14/100',
      }),
      status: 206,
    }));

    const transport = new FileStreamTransport();
    const chunks: Uint8Array[] = [];
    transport.connect(
      { url: '/stream/file' },
      {
        onChunk: (chunk) => {
          const data = chunk as Uint8Array;
          bytesRead += data.byteLength;
          chunks.push(data);
        },
        onStatus: () => undefined,
      },
    );

    await vi.waitFor(() => expect(bytesRead).toBe(5));
    transport.close();
    expect(chunks).toHaveLength(2);
  });

  it('does not start a downloader request for an invalid descriptor', () => {
    expect(() => validateFileDownloadDescriptor({ url: '', filename: '', request_id: '' }))
      .toThrow();
  });
});

describe('fallback transports', () => {
  it('polling uses cursor query parameters', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      text: () => Promise.resolve('{"value":1}'),
      headers: new Headers({ 'X-Stream-Cursor': '42' }),
    });
    vi.stubGlobal('fetch', fetchMock);

    const transport = new PollingTransport();
    const chunks: string[] = [];
    transport.connect(
      { url: '/events', lastCursor: '41' },
      { onChunk: (chunk) => chunks.push(String(chunk)), onStatus: () => undefined },
    );

    await vi.waitFor(() => expect(chunks).toEqual(['{"value":1}']));
    transport.close();
    expect(fetchMock.mock.calls[0][0]).toContain('cursor=41');
  });

  it('WebSocket transport reconnects, restores cursor and control frames', async () => {
    vi.useFakeTimers();
    const sockets: Array<{
      readyState: number;
      onopen: (() => void) | null;
      onclose: (() => void) | null;
      onerror: (() => void) | null;
      onmessage: ((event: MessageEvent) => void) | null;
      send: ReturnType<typeof vi.fn>;
      close: ReturnType<typeof vi.fn>;
    }> = [];
    class WebSocketMock {
      static OPEN = 1;
      readyState = 1;
      onopen: (() => void) | null = null;
      onclose: (() => void) | null = null;
      onerror: (() => void) | null = null;
      onmessage: ((event: MessageEvent) => void) | null = null;
      send = vi.fn();
      close = vi.fn(() => {
        this.readyState = 3;
      });
      constructor(_url: string) {
        sockets.push(this);
      }
    }
    vi.stubGlobal('WebSocket', WebSocketMock);

    const transport = new WebSocketTransport();
    const statuses: string[] = [];
    const chunks: Array<{ chunk: string; cursor?: string }> = [];
    transport.connect(
      {
        url: 'ws://localhost/events',
        lastCursor: '41',
        initialBackoffMs: 10,
        maxBackoffMs: 100,
        maxRetries: 3,
      },
      {
        onChunk: (chunk, cursor) => chunks.push({ chunk: String(chunk), cursor }),
        onStatus: (status) => statuses.push(status),
      },
    );

    sockets[0].onopen?.();
    transport.sendControl({ type: 'filter', value: 'ERROR' });
    sockets[0].onmessage?.({ data: '{"cursor":"42","value":1}' } as MessageEvent);
    sockets[0].onclose?.();

    await vi.advanceTimersByTimeAsync(100);
    sockets[1].onopen?.();

    expect(statuses).toEqual(expect.arrayContaining(['connecting', 'streaming', 'reconnecting']));
    expect(chunks).toEqual([{ chunk: '{"cursor":"42","value":1}', cursor: '42' }]);
    expect(sockets[1].send).toHaveBeenCalledWith('{"type":"resume","cursor":"42"}');
    expect(sockets[1].send).toHaveBeenCalledWith('{"type":"filter","value":"ERROR"}');
    transport.close();
    expect(statuses.at(-1)).toBe('closed');
    vi.useRealTimers();
  });

  it('WebSocket transport stops after retry exhaustion', async () => {
    vi.useFakeTimers();
    const sockets: Array<{
      readyState: number;
      onopen: (() => void) | null;
      onclose: (() => void) | null;
      onerror: (() => void) | null;
      onmessage: ((event: MessageEvent) => void) | null;
      send: ReturnType<typeof vi.fn>;
      close: ReturnType<typeof vi.fn>;
    }> = [];
    class WebSocketMock {
      static OPEN = 1;
      readyState = 3;
      onopen: (() => void) | null = null;
      onclose: (() => void) | null = null;
      onerror: (() => void) | null = null;
      onmessage: ((event: MessageEvent) => void) | null = null;
      send = vi.fn();
      close = vi.fn();
      constructor(_url: string) {
        sockets.push(this);
      }
    }
    vi.stubGlobal('WebSocket', WebSocketMock);

    const transport = new WebSocketTransport();
    const statuses: string[] = [];
    transport.connect(
      {
        url: 'ws://localhost/events',
        initialBackoffMs: 10,
        maxBackoffMs: 20,
        maxRetries: 2,
      },
      {
        onChunk: () => undefined,
        onStatus: (status, error) => statuses.push(error ? `${status}:${error}` : status),
      },
    );

    sockets[0].onclose?.();
    await vi.advanceTimersByTimeAsync(20);
    sockets[1].onclose?.();
    await vi.advanceTimersByTimeAsync(40);
    sockets[2].onclose?.();
    await vi.advanceTimersByTimeAsync(100);
    expect(statuses).toContain('reconnecting');
    expect(statuses.at(-1)).toBe('error:WebSocket reconnection retries exhausted');
    vi.useRealTimers();
  });
});

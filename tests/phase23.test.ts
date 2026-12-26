import { describe, expect, it, vi } from 'vitest';
import { CsvCodec } from '../src/lib/codecs/csv';
import { Base64Codec, LengthPrefixedCodec, RawCodec } from '../src/lib/codecs/binary';
import { toMetricEnvelope, toTraceEnvelope } from '../src/lib/codecs/otel';
import { PollingTransport } from '../src/lib/transports/polling';
import { WebSocketTransport } from '../src/lib/transports/webSocket';
import { ArrowIpcCodec, MessagePackCodec } from '../src/lib/codecs/structuredBinary';
import { tableFromArrays, tableToIPC } from 'apache-arrow';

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

  it('WebSocket transport closes and reports closed state', () => {
    const close = vi.fn();
    const send = vi.fn();
    const WebSocketMock = class {
      static OPEN = 1;
      readyState = 1;
      onopen: (() => void) | null = null;
      onerror: (() => void) | null = null;
      onclose: (() => void) | null = null;
      onmessage: ((event: MessageEvent) => void) | null = null;
      close = close;
      send = send;
    };
    vi.stubGlobal('WebSocket', WebSocketMock);

    const transport = new WebSocketTransport();
    const statuses: string[] = [];
    transport.connect({ url: 'ws://localhost/events' }, {
      onChunk: () => undefined,
      onStatus: (status) => statuses.push(status),
    });
    transport.close();
    expect(close).toHaveBeenCalled();
    expect(transport.sendControl({ type: 'filter', value: 'ERROR' })).toBe(false);
  });
});

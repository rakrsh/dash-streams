import { describe, expect, it } from 'vitest';
import { NdjsonCodec } from '../src/lib/codecs/ndjson';

describe('NdjsonCodec', () => {
  it('handles chunk boundaries without losing JSON lines', () => {
    const codec = new NdjsonCodec();
    expect(codec.decode('{"value":')).toEqual([]);

    const events = codec.decode('1}\n{"value":');
    expect(events).toHaveLength(1);
    expect(events[0].payload).toEqual({ value: 1 });
    expect(codec.decode('2}\n')).toHaveLength(1);
  });

  it('quarantines malformed lines and continues', () => {
    const codec = new NdjsonCodec();
    const events = codec.decode('{"ok":true}\n{bad\n{"ok":false}\n');

    expect(events).toHaveLength(2);
    expect(codec.parseErrors).toBe(1);
  });

  it('can flush a final unterminated line', () => {
    const codec = new NdjsonCodec();
    expect(codec.decode('{"value":3}', 'cursor-1')).toEqual([]);

    const events = codec.flush('cursor-1');
    expect(events).toHaveLength(1);
    expect(events[0].cursor).toBe('cursor-1');
  });
});

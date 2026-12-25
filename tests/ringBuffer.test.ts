import { describe, expect, it } from 'vitest';
import { RingBuffer } from '../src/lib/buffer/ringBuffer';
import { StreamEnvelope } from '../src/lib/types';

function envelope(id: number, byteSize = 1): StreamEnvelope<number> {
  return { ts: id, kind: 'event', payload: id, byteSize };
}

describe('RingBuffer', () => {
  it('evicts oldest items for item overflow', () => {
    const buffer = new RingBuffer<number>({
      maxItems: 2,
      maxBytes: 100,
      overflowPolicy: 'drop-oldest',
    });

    expect(buffer.push(envelope(1))).toBe(true);
    expect(buffer.push(envelope(2))).toBe(true);
    expect(buffer.push(envelope(3))).toBe(true);

    expect(buffer.snapshot().map((item) => item.payload)).toEqual([2, 3]);
    expect(buffer.dropped).toBe(1);
  });

  it('evicts oldest items for byte overflow', () => {
    const buffer = new RingBuffer<number>({
      maxItems: 10,
      maxBytes: 5,
      overflowPolicy: 'drop-oldest',
    });

    buffer.push(envelope(1, 3));
    buffer.push(envelope(2, 3));
    expect(buffer.snapshot().map((item) => item.payload)).toEqual([2]);
    expect(buffer.bytes).toBe(3);
  });

  it('rejects oversized envelopes and preserves existing items', () => {
    const buffer = new RingBuffer<number>({
      maxItems: 10,
      maxBytes: 5,
      overflowPolicy: 'drop-oldest',
    });

    buffer.push(envelope(1, 2));
    expect(buffer.push(envelope(2, 6))).toBe(false);
    expect(buffer.snapshot().map((item) => item.payload)).toEqual([1]);
    expect(buffer.dropped).toBe(1);
  });

  it('does not mutate in pause-upstream mode', () => {
    const buffer = new RingBuffer<number>({
      maxItems: 2,
      maxBytes: 100,
      overflowPolicy: 'pause-upstream',
    });

    buffer.push(envelope(1));
    buffer.push(envelope(2));
    expect(buffer.push(envelope(3))).toBe(false);
    expect(buffer.snapshot().map((item) => item.payload)).toEqual([1, 2]);
  });

  it('deterministically samples overflow envelopes', () => {
    const buffer = new RingBuffer<number>({
      maxItems: 2,
      maxBytes: 100,
      overflowPolicy: 'sample',
    });

    buffer.push(envelope(1));
    buffer.push(envelope(2));
    expect(buffer.push(envelope(3))).toBe(false);
    expect(buffer.push(envelope(4))).toBe(true);
    expect(buffer.snapshot().map((item) => item.payload)).toEqual([2, 4]);
  });
});

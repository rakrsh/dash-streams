import { describe, expect, it } from 'vitest';
import { RingBuffer } from '../src/lib/buffer/ringBuffer';

describe('ring buffer benchmark gate', () => {
  it('ingests 10k envelopes in a bounded buffer', () => {
    const buffer = new RingBuffer<string>({
      maxItems: 5000,
      maxBytes: 1024 * 1024,
      overflowPolicy: 'drop-oldest',
    });
    const started = performance.now();

    for (let index = 0; index < 10_000; index += 1) {
      buffer.push({
        ts: index,
        kind: 'log',
        payload: `message-${index}`,
        byteSize: 24,
      });
    }

    const elapsedMs = performance.now() - started;
    const envelopesPerSecond = Math.round(10_000 / (elapsedMs / 1000));
    console.log(`ring-buffer throughput: ${envelopesPerSecond} envelopes/sec`);

    expect(buffer.length).toBe(5000);
    expect(buffer.dropped).toBe(5000);
    expect(elapsedMs).toBeLessThan(2000);
  });
});

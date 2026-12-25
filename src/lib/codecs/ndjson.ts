import { StreamEnvelope } from '../types';

/**
 * Line-framed NDJSON decoder that safely handles split chunk boundaries
 * and quarantines malformed JSON lines instead of crashing the stream.
 */
export class NdjsonCodec {
  private remainder = '';
  public parseErrors = 0;

  decode(chunk: string, cursor?: string): StreamEnvelope<unknown>[] {
    const combined = this.remainder + chunk;
    const lines = combined.split(/\r?\n/);
    this.remainder = lines.pop() ?? '';

    return this.decodeLines(lines, cursor);
  }

  flush(cursor?: string): StreamEnvelope<unknown>[] {
    if (!this.remainder) return [];
    const line = this.remainder;
    this.remainder = '';
    return this.decodeLines([line], cursor);
  }

  private decodeLines(lines: string[], cursor?: string): StreamEnvelope<unknown>[] {
    const envelopes: StreamEnvelope<unknown>[] = [];
    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed) continue;
      try {
        const parsed = JSON.parse(trimmed);
        const byteSize = new TextEncoder().encode(trimmed).byteLength;
        envelopes.push({
          ts: typeof parsed?.ts === 'number' ? parsed.ts : Date.now(),
          kind: parsed?.kind ?? 'event',
          severity: parsed?.severity,
          payload: parsed,
          cursor: parsed?.cursor ?? cursor,
          byteSize,
        });
      } catch {
        this.parseErrors += 1;
      }
    }
    return envelopes;
  }

  reset(): void {
    this.remainder = '';
  }
}

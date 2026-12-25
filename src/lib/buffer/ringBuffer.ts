import { OverflowPolicy, StreamEnvelope } from '../types';

export interface RingBufferOptions {
  maxItems: number;
  maxBytes: number;
  overflowPolicy: OverflowPolicy;
}

/**
 * Bounded ring buffer enforcing both item count and approximate byte budgets.
 */
export class RingBuffer<T = unknown> {
  private items: StreamEnvelope<T>[] = [];
  private currentBytes = 0;
  private droppedCount = 0;
  private sampleCounter = 0;

  constructor(private readonly options: RingBufferOptions) {}

  push(envelope: StreamEnvelope<T>): boolean {
    if (
      this.options.maxItems <= 0 ||
      this.options.maxBytes <= 0 ||
      envelope.byteSize > this.options.maxBytes
    ) {
      this.droppedCount += 1;
      return false;
    }

    const wouldOverflow = (): boolean =>
      this.items.length >= this.options.maxItems ||
      this.currentBytes + envelope.byteSize > this.options.maxBytes;

    if (wouldOverflow()) {
      if (this.options.overflowPolicy === 'pause-upstream') {
        return false;
      }

      if (this.options.overflowPolicy === 'sample') {
        this.sampleCounter += 1;
        if (this.sampleCounter % 2 !== 0) {
          this.droppedCount += 1;
          return false;
        }
      }
    }

    if (this.options.overflowPolicy === 'drop-oldest') {
      while (
        this.items.length >= this.options.maxItems ||
        this.currentBytes + envelope.byteSize > this.options.maxBytes
      ) {
        const evicted = this.items.shift();
        if (!evicted) break;
        this.currentBytes -= evicted.byteSize;
        this.droppedCount += 1;
      }
    } else if (this.options.overflowPolicy === 'sample') {
      while (
        this.items.length >= this.options.maxItems ||
        this.currentBytes + envelope.byteSize > this.options.maxBytes
      ) {
        const evicted = this.items.shift();
        if (!evicted) break;
        this.currentBytes -= evicted.byteSize;
        this.droppedCount += 1;
      }
    }

    if (this.items.length < this.options.maxItems &&
      this.currentBytes + envelope.byteSize <= this.options.maxBytes) {
      this.items.push(envelope);
      this.currentBytes += envelope.byteSize;
      return true;
    }

    this.droppedCount += 1;
    return false;
  }

  snapshot(): StreamEnvelope<T>[] {
    return this.items.slice();
  }

  clear(): void {
    this.items = [];
    this.currentBytes = 0;
  }

  get dropped(): number {
    return this.droppedCount;
  }

  get bytes(): number {
    return this.currentBytes;
  }

  get length(): number {
    return this.items.length;
  }
}

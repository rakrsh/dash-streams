import { tableFromIPC } from 'apache-arrow';
import { Packr } from 'msgpackr';

export class ArrowIpcCodec {
  decode(chunks: Uint8Array[]): Record<string, unknown>[] {
    if (chunks.length === 0) return [];
    const total = chunks.reduce((sum, chunk) => sum + chunk.length, 0);
    const input = new Uint8Array(total);
    let offset = 0;
    for (const chunk of chunks) {
      input.set(chunk, offset);
      offset += chunk.length;
    }

    try {
      const table = tableFromIPC(input);
      return table.toArray().map((row) => Object.fromEntries(row));
    } catch {
      return [];
    }
  }
}

export class MessagePackCodec {
  private readonly packr = new Packr();
  public parseErrors = 0;

  decode(chunk: Uint8Array): unknown | null {
    try {
      return this.packr.unpack(chunk);
    } catch {
      this.parseErrors += 1;
      return null;
    }
  }

  encode(payload: unknown): Uint8Array {
    return this.packr.pack(payload);
  }
}

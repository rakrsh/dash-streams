export interface SseFrame {
  data: string;
  event?: string;
  id?: string;
  retryMs?: number;
}

export class SseFrameDecoder {
  private buffer = '';

  decode(chunk: string): SseFrame[] {
    this.buffer += chunk;
    const frames = this.buffer.split(/\r?\n\r?\n/);
    this.buffer = frames.pop() ?? '';

    const events: SseFrame[] = [];
    for (const frame of frames) {
      const event = this.parseFrame(frame);
      if (event) events.push(event);
    }
    return events;
  }

  reset(): void {
    this.buffer = '';
  }

  private parseFrame(frame: string): SseFrame | null {
    let id: string | undefined;
    let eventName: string | undefined;
    let retryMs: number | undefined;
    const dataLines: string[] = [];

    for (const line of frame.split(/\r?\n/)) {
      if (line.startsWith(':') || line === '') continue;

      const colon = line.indexOf(':');
      const field = colon === -1 ? line : line.slice(0, colon);
      const value = colon === -1 ? '' : line.slice(colon + 1).replace(/^ /, '');

      if (field === 'id' && !value.includes('\0')) id = value;
      if (field === 'event') eventName = value;
      if (field === 'retry' && /^\d+$/.test(value)) {
        retryMs = Number(value);
      }
      if (field === 'data') dataLines.push(value);
    }

    if (dataLines.length === 0) {
      return id || eventName || retryMs !== undefined
        ? { data: '', id, event: eventName, retryMs }
        : null;
    }

    return {
      data: dataLines.join('\n'),
      id,
      event: eventName,
      retryMs,
    };
  }
}

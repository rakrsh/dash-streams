import { StreamStatus, TransportAdapter, TransportConfig } from '../types';

export class PollingTransport implements TransportAdapter {
  readonly type = 'polling' as const;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private closed = false;
  private paused = false;
  private cursor: string | null = null;

  connect(
    config: TransportConfig,
    handlers: {
      onChunk: (chunk: string | Uint8Array, cursor?: string) => void;
      onStatus: (status: StreamStatus, error?: string) => void;
    }
  ): void {
    this.closed = false;
    this.cursor = config.lastCursor ?? null;
    handlers.onStatus('connecting');
    void this.loop(config, handlers);
  }

  private async loop(
    config: TransportConfig,
    handlers: {
      onChunk: (chunk: string | Uint8Array, cursor?: string) => void;
      onStatus: (status: StreamStatus, error?: string) => void;
    }
  ): Promise<void> {
    const interval = 1000;
    while (!this.closed) {
      if (!this.paused) {
        try {
          const separator = config.url.includes('?') ? '&' : '?';
          const url = this.cursor
            ? `${config.url}${separator}cursor=${encodeURIComponent(this.cursor)}`
            : config.url;
          const response = await fetch(url, { headers: config.headers });
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          const payload = await response.text();
          const nextCursor = response.headers.get('Last-Event-ID') ??
            response.headers.get('X-Stream-Cursor');
          if (payload) handlers.onChunk(payload, nextCursor ?? this.cursor ?? undefined);
          if (nextCursor) this.cursor = nextCursor;
          handlers.onStatus('streaming');
        } catch (error) {
          handlers.onStatus('error', error instanceof Error ? error.message : String(error));
          await new Promise((resolve) => setTimeout(resolve, interval));
          continue;
        }
      }
      await new Promise((resolve) => {
        this.timer = setTimeout(resolve, interval);
      });
    }
    handlers.onStatus('closed');
  }

  pause(): void {
    this.paused = true;
  }

  resume(): void {
    this.paused = false;
  }

  close(): void {
    this.closed = true;
    if (this.timer) clearTimeout(this.timer);
  }
}

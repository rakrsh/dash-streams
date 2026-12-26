import { StreamStatus, TransportAdapter, TransportConfig } from '../types';
import { SseFrameDecoder } from './sseDecoder';

class FatalTransportError extends Error {}

/**
 * Fetch-based SSE transport allowing custom auth headers (unlike EventSource)
 * and exponential backoff with jitter + Last-Event-ID resume.
 */
export class FetchSseTransport implements TransportAdapter {
  readonly type = 'sse' as const;
  private abortController: AbortController | null = null;
  private closed = false;
  private retryCount = 0;
  private lastCursor: string | null = null;
  private paused = false;
  private serverRetryMs: number | null = null;

  connect(
    config: TransportConfig,
    handlers: {
      onChunk: (chunk: string, cursor?: string) => void;
      onStatus: (status: StreamStatus, error?: string) => void;
    }
  ): void {
    this.closed = false;
    this.lastCursor = config.lastCursor ?? null;
    void this.loop(config, handlers);
  }

  private async loop(
    config: TransportConfig,
    handlers: {
      onChunk: (chunk: string, cursor?: string) => void;
      onStatus: (status: StreamStatus, error?: string) => void;
    }
  ): Promise<void> {
    const maxRetries = config.maxRetries ?? 10;
    const initialMs = config.initialBackoffMs ?? 500;
    const maxMs = config.maxBackoffMs ?? 30_000;

    while (!this.closed) {
      this.abortController = new AbortController();
      handlers.onStatus(this.retryCount === 0 ? 'connecting' : 'reconnecting');

      try {
        const headers: Record<string, string> = {
          Accept: 'text/event-stream',
          ...(config.headers ?? {}),
        };
        if (this.lastCursor) {
          headers['Last-Event-ID'] = this.lastCursor;
        }

        const res = await fetch(config.url, {
          headers,
          signal: this.abortController.signal,
        });

        if (!res.ok || !res.body) {
          if (!res.ok) {
            if (res.status === 408 || res.status === 429 || res.status >= 500) {
              throw new Error(`HTTP ${res.status}`);
            }
            throw new FatalTransportError(`HTTP ${res.status}`);
          }
          throw new Error('SSE response has no readable body');
        }

        this.retryCount = 0;
        handlers.onStatus('streaming');

        const reader = res.body.getReader();
        const decoder = new TextDecoder('utf-8');
        const frameDecoder = new SseFrameDecoder();

        while (!this.closed) {
          const heartbeatTimeoutMs = config.heartbeatTimeoutMs;
          let heartbeatTimer: ReturnType<typeof setTimeout> | undefined;
          const heartbeat = heartbeatTimeoutMs
            ? new Promise<{ timeout: true }>((resolve) => {
                heartbeatTimer = setTimeout(() => resolve({ timeout: true }), heartbeatTimeoutMs);
              })
            : null;

          const result = heartbeat
            ? await Promise.race([reader.read(), heartbeat])
            : await reader.read();
          if (heartbeatTimer) clearTimeout(heartbeatTimer);

          if ('timeout' in result) {
            this.abortController.abort();
            throw new Error('SSE heartbeat timeout');
          }

          const { done, value } = result;
          if (done) {
            if (config.closeOnDone) {
              this.closed = true;
              handlers.onStatus('closed');
              return;
            }
            break;
          }
          const text = decoder.decode(value, { stream: true });
          const frames = frameDecoder.decode(text);
          for (const frame of frames) {
            if (frame.id) this.lastCursor = frame.id;
            if (frame.retryMs !== undefined) this.serverRetryMs = frame.retryMs;
          }

          for (const line of text.split(/\r?\n/)) {
            if (line.startsWith('id:')) {
              this.lastCursor = line.slice(3).trim();
            } else if (line.startsWith('data:') && !this.paused) {
              handlers.onChunk(line.slice(5).trimStart(), this.lastCursor ?? undefined);
            }
          }
        }
      } catch (err) {
        if (this.closed) break;
        if (err instanceof FatalTransportError) {
          handlers.onStatus('error', err.message);
          return;
        }
        this.retryCount += 1;
        if (this.retryCount > maxRetries) {
          handlers.onStatus('error', err instanceof Error ? err.message : String(err));
          return;
        }
        const backoff = this.serverRetryMs ??
          Math.floor(Math.random() * Math.min(maxMs, initialMs * 2 ** (this.retryCount - 1)));
        this.serverRetryMs = null;
        await new Promise((resolve) => setTimeout(resolve, backoff));
      }
    }
    handlers.onStatus('closed');
  }

  close(): void {
    this.closed = true;
    this.abortController?.abort();
  }

  pause(): void {
    this.paused = true;
  }

  resume(): void {
    this.paused = false;
  }
}

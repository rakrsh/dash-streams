import { StreamStatus, TransportAdapter, TransportConfig } from '../types';

export interface FileStreamStats {
  receivedBytes: number;
  totalBytes: number | null;
  complete: boolean;
  contentType: string | null;
  filename: string | null;
}

export class FileStreamTransport implements TransportAdapter {
  readonly type = 'fetch' as const;
  private controller: AbortController | null = null;
  private paused = false;
  private closed = false;

  connect(
    config: TransportConfig,
    handlers: {
      onChunk: (chunk: string | Uint8Array, cursor?: string) => void;
      onStatus: (status: StreamStatus, error?: string) => void;
    }
  ): void {
    this.closed = false;
    this.controller = new AbortController();
    void this.stream(config, handlers);
  }

  private async stream(
    config: TransportConfig,
    handlers: {
      onChunk: (chunk: string | Uint8Array, cursor?: string) => void;
      onStatus: (status: StreamStatus, error?: string) => void;
    }
  ): Promise<void> {
    handlers.onStatus('connecting');
    try {
      const response = await fetch(config.url, {
        headers: config.headers,
        signal: this.controller?.signal,
      });
      if (!response.ok || !response.body) {
        throw new Error(`HTTP ${response.status}`);
      }
      handlers.onStatus('streaming');
      const reader = response.body.getReader();
      let receivedBytes = 0;
      const contentLength = response.headers.get('Content-Length');
      let totalBytes: number | null = contentLength ? Number(contentLength) : null;
      if (totalBytes !== null && !Number.isFinite(totalBytes)) totalBytes = null;
      const contentRange = response.headers.get('Content-Range');
      if (contentRange) {
        const match = /\/(\d+|\*)$/.exec(contentRange);
        if (match?.[1] && match[1] !== '*') totalBytes = Number(match[1]);
      }

      while (!this.closed) {
        if (this.paused) {
          await new Promise((resolve) => setTimeout(resolve, 50));
          continue;
        }
        const { done, value } = await reader.read();
        if (done) break;
        receivedBytes += value.byteLength;
        handlers.onChunk(value.slice(), `${receivedBytes}/${totalBytes ?? '*'}`);
      }
      if (!this.closed) handlers.onStatus('closed');
    } catch (error) {
      if (!this.closed) {
        handlers.onStatus('error', error instanceof Error ? error.message : String(error));
      }
    }
  }

  pause(): void {
    this.paused = true;
  }

  resume(): void {
    this.paused = false;
  }

  close(): void {
    this.closed = true;
    this.controller?.abort();
  }
}

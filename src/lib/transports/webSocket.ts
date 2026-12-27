import { StreamStatus, TransportAdapter, TransportConfig } from '../types';

export class WebSocketTransport implements TransportAdapter {
  readonly type = 'websocket' as const;
  private socket: WebSocket | null = null;
  private closed = false;
  private paused = false;
  private config: TransportConfig | null = null;
  private handlers: {
    onChunk: (chunk: string | Uint8Array, cursor?: string) => void;
    onStatus: (status: StreamStatus, error?: string) => void;
  } | null = null;
  private retryCount = 0;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private lastCursor: string | null = null;
  private controls: Array<Record<string, unknown>> = [];

  sendControl(control: Record<string, unknown>): boolean {
    this.controls.push(control);
    if (!this.socket || this.socket.readyState !== WebSocket.OPEN) return false;
    this.socket.send(JSON.stringify(control));
    return true;
  }

  connect(
    config: TransportConfig,
    handlers: {
      onChunk: (chunk: string | Uint8Array, cursor?: string) => void;
      onStatus: (status: StreamStatus, error?: string) => void;
    }
  ): void {
    this.closed = false;
    this.paused = false;
    this.config = config;
    this.handlers = handlers;
    this.lastCursor = config.lastCursor ?? null;
    this.retryCount = 0;
    handlers.onStatus('connecting');
    this.openSocket();
  }

  private openSocket(): void {
    if (this.closed || !this.config || !this.handlers) return;
    const socket = new WebSocket(this.config.url);
    this.socket = socket;
    const handlers = this.handlers;

    socket.onopen = () => {
      this.retryCount = 0;
      if (this.lastCursor) {
        socket.send(JSON.stringify({ type: 'resume', cursor: this.lastCursor }));
      }
      for (const control of this.controls) {
        socket.send(JSON.stringify(control));
      }
      handlers.onStatus('streaming');
    };
    socket.onerror = () => {
      if (!this.closed) handlers.onStatus('error', 'WebSocket error');
    };
    socket.onclose = () => {
      if (this.closed) {
        handlers.onStatus('closed');
        return;
      }
      this.scheduleReconnect();
    };
    socket.onmessage = (event) => {
      if (this.paused) return;
      if (typeof event.data === 'string') {
        const cursor = this.extractCursor(event.data);
        if (cursor) this.lastCursor = cursor;
        handlers.onChunk(event.data, cursor ?? this.lastCursor ?? undefined);
      } else if (event.data instanceof ArrayBuffer) {
        handlers.onChunk(new Uint8Array(event.data), this.lastCursor ?? undefined);
      } else if (event.data instanceof Blob) {
        void event.data.arrayBuffer().then((buffer) =>
          handlers.onChunk(new Uint8Array(buffer), this.lastCursor ?? undefined),
        );
      }
    };
  }

  private extractCursor(chunk: string): string | null {
    try {
      const payload = JSON.parse(chunk);
      const cursor = payload?.cursor ?? payload?.lastCursor ?? payload?.last_cursor;
      return typeof cursor === 'string' || typeof cursor === 'number'
        ? String(cursor)
        : null;
    } catch {
      return null;
    }
  }

  private scheduleReconnect(): void {
    if (this.closed || !this.config || !this.handlers) return;
    const maxRetries = this.config.maxRetries ?? 10;
    if (this.retryCount >= maxRetries) {
      this.handlers.onStatus('error', 'WebSocket reconnection retries exhausted');
      return;
    }
    this.retryCount += 1;
    this.handlers.onStatus('reconnecting');
    const initialMs = this.config.initialBackoffMs ?? 500;
    const maxMs = this.config.maxBackoffMs ?? 30_000;
    const exponential = Math.min(maxMs, initialMs * 2 ** (this.retryCount - 1));
    const jitter = Math.floor(Math.random() * exponential);
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.openSocket();
    }, jitter);
  }

  pause(): void {
    this.paused = true;
  }

  resume(): void {
    this.paused = false;
  }

  close(): void {
    this.closed = true;
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    this.socket?.close();
    this.socket = null;
    this.handlers?.onStatus('closed');
  }
}

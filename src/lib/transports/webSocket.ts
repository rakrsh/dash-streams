import { StreamStatus, TransportAdapter, TransportConfig } from '../types';

export class WebSocketTransport implements TransportAdapter {
  readonly type = 'websocket' as const;
  private socket: WebSocket | null = null;
  private closed = false;
  private paused = false;
  sendControl(control: Record<string, unknown>): boolean {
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
    handlers.onStatus('connecting');

    const socket = new WebSocket(config.url);
    this.socket = socket;

    socket.onopen = () => handlers.onStatus('streaming');
    socket.onerror = () => handlers.onStatus('error', 'WebSocket error');
    socket.onclose = () => {
      if (!this.closed) handlers.onStatus('reconnecting');
      else handlers.onStatus('closed');
    };
    socket.onmessage = (event) => {
      if (this.paused) return;
      if (typeof event.data === 'string') {
        handlers.onChunk(event.data);
      } else if (event.data instanceof ArrayBuffer) {
        handlers.onChunk(new Uint8Array(event.data));
      } else if (event.data instanceof Blob) {
        void event.data.arrayBuffer().then((buffer) => handlers.onChunk(new Uint8Array(buffer)));
      }
    };
  }

  pause(): void {
    this.paused = true;
  }

  resume(): void {
    this.paused = false;
  }

  close(): void {
    this.closed = true;
    this.socket?.close();
    this.socket = null;
  }
}

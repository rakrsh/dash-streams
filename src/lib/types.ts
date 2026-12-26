export type StreamKind = 'log' | 'metric' | 'trace' | 'event' | 'raw';
export type StreamSeverity = 'TRACE' | 'DEBUG' | 'INFO' | 'WARN' | 'ERROR' | 'FATAL';
export type StreamStatus =
  | 'idle'
  | 'connecting'
  | 'streaming'
  | 'reconnecting'
  | 'paused'
  | 'error'
  | 'closed';

export type TransportType = 'sse' | 'websocket' | 'fetch' | 'polling';
export type CodecType = 'text' | 'ansi' | 'ndjson' | 'csv' | 'raw' | 'base64' | 'arrow' | 'messagepack';
export type OverflowPolicy = 'drop-oldest' | 'sample' | 'pause-upstream';
export type StreamColorScheme = 'auto' | 'light' | 'dark';

export interface StreamThemeProps {
  className?: string;
  style?: Record<string, string | number>;
  theme?: Record<string, unknown>;
  color_scheme?: StreamColorScheme;
}

export interface StreamEnvelope<T = unknown> {
  ts: number;
  kind: StreamKind;
  payload: T;
  cursor?: string;
  severity?: StreamSeverity;
  byteSize: number;
}

export interface StreamStats {
  received: number;
  dropped: number;
  parseErrors: number;
  bytes: number;
  buffered: number;
}

export interface TransportConfig {
  url: string;
  headers?: Record<string, string>;
  lastCursor?: string | null;
  maxRetries?: number;
  initialBackoffMs?: number;
  maxBackoffMs?: number;
  heartbeatTimeoutMs?: number;
  closeOnDone?: boolean;
}

export interface TransportAdapter {
  readonly type: TransportType;
  connect(
    config: TransportConfig,
    handlers: {
      onChunk: (chunk: string | Uint8Array, cursor?: string) => void;
      onStatus: (status: StreamStatus, error?: string) => void;
    }
  ): void;
  pause?(): void;
  resume?(): void;
  sendControl?(control: Record<string, unknown>): boolean;
  close(): void;
}

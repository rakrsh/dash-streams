import { StreamEnvelope, StreamSeverity } from '../types';

export interface MetricPayload {
  name: string;
  value: number;
  unit?: string;
  attributes?: Record<string, unknown>;
}

export interface TracePayload {
  traceId: string;
  spanId: string;
  parentSpanId?: string;
  name: string;
  status?: string;
  durationMs?: number;
  attributes?: Record<string, unknown>;
}

export function toMetricEnvelope(
  payload: unknown,
  cursor?: string,
  timestamp = Date.now()
): StreamEnvelope<MetricPayload> | null {
  if (!payload || typeof payload !== 'object') return null;
  const value = payload as Record<string, unknown>;
  if (typeof value.name !== 'string' || typeof value.value !== 'number') return null;
  return {
    ts: typeof value.ts === 'number' ? value.ts : timestamp,
    kind: 'metric',
    cursor,
    payload: {
      name: value.name,
      value: value.value,
      unit: typeof value.unit === 'string' ? value.unit : undefined,
      attributes: typeof value.attributes === 'object'
        ? value.attributes as Record<string, unknown>
        : undefined,
    },
    byteSize: new TextEncoder().encode(JSON.stringify(value)).byteLength,
  };
}

export function toTraceEnvelope(
  payload: unknown,
  cursor?: string,
  timestamp = Date.now()
): StreamEnvelope<TracePayload> | null {
  if (!payload || typeof payload !== 'object') return null;
  const value = payload as Record<string, unknown>;
  if (typeof value.traceId !== 'string' || typeof value.spanId !== 'string' ||
    typeof value.name !== 'string') return null;

  return {
    ts: typeof value.ts === 'number' ? value.ts : timestamp,
    kind: 'trace',
    cursor,
    severity: typeof value.severity === 'string'
      ? value.severity as StreamSeverity
      : undefined,
    payload: {
      traceId: value.traceId,
      spanId: value.spanId,
      parentSpanId: typeof value.parentSpanId === 'string' ? value.parentSpanId : undefined,
      name: value.name,
      status: typeof value.status === 'string' ? value.status : undefined,
      durationMs: typeof value.durationMs === 'number' ? value.durationMs : undefined,
      attributes: typeof value.attributes === 'object'
        ? value.attributes as Record<string, unknown>
        : undefined,
    },
    byteSize: new TextEncoder().encode(JSON.stringify(value)).byteLength,
  };
}

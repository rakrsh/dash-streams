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

export function fromOtlpJson(payload: unknown): StreamEnvelope<MetricPayload>[] {
  if (!payload || typeof payload !== 'object') return [];
  const root = payload as Record<string, unknown>;
  const resourceMetrics = Array.isArray(root.resourceMetrics)
    ? root.resourceMetrics as Record<string, unknown>[]
    : [];
  const envelopes: StreamEnvelope<MetricPayload>[] = [];

  for (const resourceMetric of resourceMetrics) {
    const scopeMetrics = Array.isArray(resourceMetric.scopeMetrics)
      ? resourceMetric.scopeMetrics as Record<string, unknown>[]
      : [];
    for (const scopeMetric of scopeMetrics) {
      const metrics = Array.isArray(scopeMetric.metrics)
        ? scopeMetric.metrics as Record<string, unknown>[]
        : [];
      for (const metric of metrics) {
        const name = typeof metric.name === 'string' ? metric.name : null;
        if (!name) continue;
        const data = (metric.gauge ?? metric.sum ?? metric.histogram) as Record<string, unknown> | undefined;
        const points = data && Array.isArray(data.dataPoints)
          ? data.dataPoints as Record<string, unknown>[]
          : [];
        for (const point of points) {
          const rawValueCandidate = point.asDouble ?? point.asInt ?? point.value;
          const rawValue = typeof rawValueCandidate === 'number'
            ? rawValueCandidate
            : typeof rawValueCandidate === 'string' && rawValueCandidate.trim()
              ? Number(rawValueCandidate)
              : null;
          if (rawValue === null || !Number.isFinite(rawValue)) continue;
          const ts = typeof point.timeUnixNano === 'string'
            ? Number(point.timeUnixNano) / 1_000_000
            : typeof point.timeUnixNano === 'number'
              ? point.timeUnixNano / 1_000_000
              : typeof point.startTimeUnixNano === 'string'
                ? Number(point.startTimeUnixNano) / 1_000_000
                : Date.now();
          const attributes = point.attributes && typeof point.attributes === 'object'
            ? point.attributes as Record<string, unknown>
            : undefined;
          envelopes.push({
            ts,
            kind: 'metric',
            payload: { name, value: rawValue, unit: typeof metric.unit === 'string' ? metric.unit : undefined, attributes },
            byteSize: new TextEncoder().encode(JSON.stringify(metric)).byteLength,
          });
        }
      }
    }
  }
  return envelopes;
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

export function fromOtlpTraceJson(payload: unknown): StreamEnvelope<TracePayload>[] {
  if (!payload || typeof payload !== 'object') return [];
  const root = payload as Record<string, unknown>;
  const resourceSpans = Array.isArray(root.resourceSpans)
    ? root.resourceSpans as Record<string, unknown>[]
    : [];
  const envelopes: StreamEnvelope<TracePayload>[] = [];

  for (const resourceSpan of resourceSpans) {
    const scopeSpans = Array.isArray(resourceSpan.scopeSpans)
      ? resourceSpan.scopeSpans as Record<string, unknown>[]
      : [];
    for (const scopeSpan of scopeSpans) {
      const spans = Array.isArray(scopeSpan.spans)
        ? scopeSpan.spans as Record<string, unknown>[]
        : [];
      for (const span of spans) {
        if (typeof span.traceId !== 'string' || typeof span.spanId !== 'string') continue;
        if (typeof span.name !== 'string') continue;
        const start = typeof span.startTimeUnixNano === 'string'
          ? Number(span.startTimeUnixNano)
          : typeof span.startTimeUnixNano === 'number'
            ? span.startTimeUnixNano
            : 0;
        const end = typeof span.endTimeUnixNano === 'string'
          ? Number(span.endTimeUnixNano)
          : typeof span.endTimeUnixNano === 'number'
            ? span.endTimeUnixNano
            : start;
        const durationMs = Number.isFinite(start) && Number.isFinite(end)
          ? Math.max(0, (end - start) / 1_000_000)
          : undefined;
        envelopes.push({
          ts: Number.isFinite(start) ? start / 1_000_000 : Date.now(),
          kind: 'trace',
          payload: {
            traceId: span.traceId,
            spanId: span.spanId,
            parentSpanId: typeof span.parentSpanId === 'string' ? span.parentSpanId : undefined,
            name: span.name,
            status: typeof (span.status as Record<string, unknown> | undefined)?.code === 'number'
              ? String((span.status as Record<string, unknown>).code)
              : typeof span.status === 'string'
                ? span.status
                : undefined,
            durationMs,
            attributes: typeof span.attributes === 'object'
              ? span.attributes as Record<string, unknown>
              : undefined,
          },
          byteSize: new TextEncoder().encode(JSON.stringify(span)).byteLength,
        });
      }
    }
  }
  return envelopes;
}

# Architecture — `dash-streams`

## 1. Design Philosophy
Plotly Dash callbacks are stateless HTTP request/response cycles. Feeding high-frequency logs or telemetry directly into Dash callbacks causes worker starvation, browser DOM bloat, and serialization overhead. `dash-streams` isolates the **hot path** inside the browser's JavaScript runtime and exposes only **throttled control/telemetry state** back to Python callbacks.

## 2. Four-Layer Pipeline

```
[Producer: File / Redis Streams / OTel Collector / Flask / FastAPI]
                              │
             (SSE | WebSocket | Fetch Stream | Polling)
                              ▼
┌─────────────────────────────────────────────────────────────┐
│ Layer 1: Transport Adapter (`src/lib/transports/`)          │
│ • Connection state machine & exponential backoff w/ jitter  │
│ • Auth headers (Fetch SSE / WS ticket, no query-param leak) │
│ • Resume cursor (`Last-Event-ID` / byte offset / sequence)  │
│ • Heartbeat / idle timeout detection                        │
└─────────────────────────────────────────────────────────────┘
                              │ raw Uint8Array / string chunks
                              ▼
┌─────────────────────────────────────────────────────────────┐
│ Layer 2: Codec & Framing (`src/lib/codecs/`)                │
│ • Line/length-prefix framing across split TCP/UTF-8 chunks  │
│ • Parsers: text, ANSI, NDJSON, CSV, binary/base64, OTel     │
│ • Quarantine malformed frames into `parseErrors` counter    │
│ • Normalized `StreamEnvelope<T>` output                     │
└─────────────────────────────────────────────────────────────┘
                              │ StreamEnvelope[]
                              ▼
┌─────────────────────────────────────────────────────────────┐
│ Layer 3: Ring Buffer & Backpressure (`src/lib/buffer/`)     │
│ • Dual cap: `maxItems` AND `maxBytes`                       │
│ • Overflow policy: `drop-oldest` | `sample` | `pause`       │
│ • `requestAnimationFrame` batched commits to React state    │
│ • Client-side filtering (level, kind, regex)                │
└─────────────────────────────────────────────────────────────┘
            │                                  │
            ▼                                  ▼
┌───────────────────────────┐    ┌────────────────────────────┐
│ Layer 4a: Render Views    │    │ Layer 4b: Dash Bridge      │
│ • Virtualized `LogStream` │    │ • Throttled `setProps()`   │
│ • Pause-on-scroll         │    │ • `status`, `stats`,       │
│ • ANSI colors & search    │    │   `lastCursor`, `error`    │
│ • Jump-to-latest          │    │ • Optional snapshot pull   │
└───────────────────────────┘    └────────────────────────────┘
```

## 3. Connection State Machine
`idle` → `connecting` → `streaming` ↔ `reconnecting` (backoff + jitter)
`streaming` ↔ `paused` (user pause or backpressure)
Any state → `error` (fatal auth/4xx or max retries exceeded) → `closed`

## 4. Multi-Worker Server Reality
Because Gunicorn/Uvicorn workers do not share in-memory Python queues, `dash_streams.sse` stays transport-agnostic. Production deployments plug in Redis Streams, Kafka, NATS, or offset-based file tailing keyed by `stream_id`.

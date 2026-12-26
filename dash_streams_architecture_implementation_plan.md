# `dash-streams`: Architecture & Implementation Plan

> General-purpose, telemetry-aware streaming component for **Plotly Dash** supporting arbitrary formats (logs, ANSI text, NDJSON, CSV, binary/Arrow frames, metrics, traces) and transports (SSE, WebSocket, HTTP Fetch Streams, offset polling).

---

## 1. Design Philosophy

Plotly Dash callbacks are stateless HTTP request/response cycles. Feeding high-frequency logs or telemetry directly into Dash callbacks causes worker starvation, browser DOM bloat, and serialization overhead.

`dash-streams` isolates the **hot path** inside the browser's JavaScript runtime and exposes only **throttled control and telemetry state** back to Python callbacks.

---

## 2. Architecture Diagrams

### 2.1 High-Level Four-Layer Pipeline

```mermaid
flowchart TB
    subgraph Producers["Data & Telemetry Producers"]
        P1["Application Logs / File Tail"]
        P2["Redis Streams / Kafka / NATS"]
        P3["OpenTelemetry Metrics & Traces"]
        P4["Flask / FastAPI / Starlette Endpoints"]
    end

    Producers -->|"SSE | WebSocket | Fetch Stream | Polling"| L1

    subgraph Browser["Browser Runtime (TypeScript / React)"]
        direction TB
        L1["Layer 1: Transport Adapter\n• State Machine & Exponential Backoff w/ Jitter\n• Auth Headers (no query-param leaks)\n• Resume Cursor (Last-Event-ID / offset)\n• Heartbeat / Idle Timeout Detection"]
        L2["Layer 2: Codec & Framing Pipeline\n• Split TCP / UTF-8 Chunk Boundary Framing\n• Codecs: text, ANSI, NDJSON, CSV, binary/base64, OTel\n• Fault Quarantine -> parseErrors Counter\n• Normalized StreamEnvelope<T>"]
        L3["Layer 3: Ring Buffer & Backpressure\n• Dual Cap: maxItems AND maxBytes\n• overflowPolicy: drop-oldest | sample | pause-upstream\n• requestAnimationFrame (rAF) Batch Commits\n• Client-Side Filtering (level, kind, regex)"]
        L4A["Layer 4a: Render Views\n• Virtualized LogStream\n• StreamTable (NDJSON/CSV)\n• StreamSparkline (Metrics)\n• Pause-on-Scroll & Jump-to-Latest"]
        L4B["Layer 4b: Throttled Dash Bridge\n• Throttled setProps() (e.g., 500ms)\n• status, stats, lastCursor, error\n• Optional Explicit Snapshot Pull"]

        L1 -->|"raw Uint8Array / string"| L2
        L2 -->|"StreamEnvelope<T>[]" | L3
        L3 --> L4A
        L3 --> L4B
    end

    L4B -->|"Low-Frequency HTTP Callback"| Dash["Dash Python Callbacks"]
```

### 2.2 Connection State Machine

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> connecting: connect()
    connecting --> streaming: HTTP 200 / WS Open
    streaming --> reconnecting: Retryable Disconnect / Heartbeat Timeout
    reconnecting --> streaming: Backoff Success (Resume w/ Last-Event-ID)
    reconnecting --> error: Max Retries Exceeded
    connecting --> error: Fatal Auth / 4xx
    streaming --> paused: User Pause / pause-upstream
    paused --> streaming: resume()
    streaming --> closed: close() / Unmount
    paused --> closed: close() / Unmount
    error --> closed: close()
    closed --> [*]
```

### 2.3 Sequence Diagram: Hot Path vs. Dash Callback Path

```mermaid
sequenceDiagram
    autonumber
    participant S as Producer (Flask/FastAPI)
    participant T as Transport (FetchSSE / WS)
    participant C as Codec + RingBuffer
    participant UI as Virtualized View (DOM)
    participant D as Dash Python Callback

    S->>T: Chunk stream (10,000 events/sec)
    loop Every chunk
        T->>C: Raw bytes/string + cursor
        C->>C: Frame, parse, enforce maxItems/maxBytes
    end
    loop Every ~16ms (rAF)
        C->>UI: Commit bounded visible batch
    end
    loop Every throttleMs (e.g., 500ms)
        C->>D: setProps({ status, stats, lastCursor })
    end
```

---

## 3. Core Failure Modes & Mitigations

| Category | Failure Mode | Mitigation in `dash-streams` |
| :--- | :--- | :--- |
| **Backpressure & Memory** | Browser OOM or UI freeze at 50k msgs/sec | Fixed-size `RingBuffer` (`maxItems` + `maxBytes`), `rAF` batch commits, `overflowPolicy` (`drop-oldest`, `sample`, `pause-upstream`). |
| **Dash Callback Overhead** | Triggering Python callbacks per incoming message | Live stream stays in JS memory; only throttled `status`, `stats`, and `lastCursor` cross the Dash bridge. |
| **Connection Resilience** | Dropped connections, half-open sockets, worker restarts | State machine, exponential backoff with jitter, heartbeat detection, `Last-Event-ID` resume tokens. |
| **Proxy / Transport Limits** | Corporate proxies blocking WebSockets, WSGI vs ASGI | Pluggable transports: Fetch-based SSE (default), WebSocket, HTTP Fetch Stream, Offset Polling fallback. |
| **Format & Schema Drift** | Split JSON/UTF-8 chunks, malformed lines | Boundary-safe line/length-prefix framing; malformed frames quarantined into `parseErrors`. |
| **Multi-Worker Isolation** | In-memory queues not shared across Gunicorn workers | Transport-agnostic Python helpers (`dash_streams.sse`); prod uses Redis Streams / Kafka / file-tail cursor. |
| **Auth & Security** | Token leakage in URL query params, XSS in logs | Header-based auth via `fetch` SSE or short-lived tickets; sanitized ANSI/text rendering. |

---

## 3.1 Ring-Buffer Contract

The ring buffer is the bounded source of truth for hot-path memory. Every codec and transport must preserve this contract:

- **Capacity:** Both `maxItems` and `maxBytes` are hard limits. An envelope that is larger than `maxBytes` must not be inserted.
- **Byte accounting:** `byteSize` is an approximate UTF-16 or encoded-byte budget, measured consistently by each codec. It is not a guarantee of JavaScript heap usage.
- **`drop-oldest`:** Enforce item and byte limits together. Evict the oldest envelopes until the incoming envelope fits. Increment `dropped` once per evicted envelope, plus one for an oversized envelope that cannot fit.
- **`sample`:** When item or byte limits are exceeded, deterministically accept every second overflow envelope until a normal push can fit. The algorithm must be observable through tests and must never allow either limit to be exceeded.
- **`pause-upstream`:** Reject the envelope without mutating existing contents. Notify the transport or pipeline owner that backpressure is active. Resume only after a push succeeds or the caller explicitly resumes.
- **Counters:** `received` counts codec outputs before buffering. `dropped` counts rejected and evicted envelopes. `buffered` is the current item count. `bytes` is the current approximate byte budget.
- **Clear:** Reset items and byte usage, but preserve cumulative counters unless a reset operation is explicitly requested.

An implementation is invalid if it exceeds `maxItems` or `maxBytes`, mutates the buffer under `pause-upstream`, or reports a successful push for a rejected envelope.

---

## 3.2 SSE Framing & Reconnection Contract

- Parse complete SSE events using multiline `data`, optional `event`, `id`, and `retry` fields.
- Preserve partial UTF-8 and SSE frame content across network chunks.
- Flush an incomplete trailing frame only according to SSE/transport semantics; never pass partial JSON as a complete NDJSON frame.
- `Last-Event-ID` must be sent as a header by Fetch transports. Query parameters are a fallback for polling adapters, not the primary SSE mechanism.
- Retry only retryable network failures and HTTP 429/5xx responses.
- Treat HTTP 400/401/403/404 and malformed configuration as fatal states.
- Parse a server-provided `retry:` value and use it instead of the exponential backoff delay for that reconnect.
- Apply full jitter to exponential backoff, capped by `maxBackoffMs`.
- Enter `reconnecting` after a retryable disconnect; enter `error` only after retry exhaustion or a fatal response.
- Detect heartbeats and enter `reconnecting` after `heartbeatTimeoutMs` with no valid event or comment frame.

---

## 3.3 Dash Bridge Contract

Dash props are control/telemetry data, never raw stream messages.

- Allowed high-frequency bridge properties: `status`, `stats`, `lastCursor`, and `error`.
- `setProps()` is the only bridge mechanism in the browser-to-Dash direction.
- Status transitions are coalesced: only the latest state and error in each interval are emitted.
- Stats use a maximum one-call-per-interval cadence and omit unchanged snapshots only if Dash callback behavior is verified.
- Default throttle: 500 ms, with a hard target of at most 2 callback invocations per second.
- Status transitions may never overwrite the latest cursor; the bridge emits a unified snapshot when possible.
- `paused` is a UI/pipeline state, while `error` and `closed` are terminal transport states.
- An optional explicit snapshot pull may read `buffer.snapshot()` locally but must not push the snapshot through a callback on every stream update.

---

## 4. Public MVP API

The MVP should expose a small Dash component API with explicit browser-owned state:

```python
LogStream(
    id="logs",
    url="/stream/logs",
    format="ndjson",
    headers={"Authorization": "Bearer <short-lived-token>"},
    max_items=5000,
    max_bytes=10 * 1024 * 1024,
    overflow_policy="drop-oldest",
    paused=False,
    height="400px",
    throttle_ms=500,
)
```

Required read-only Dash props:

- `status`
- `stats`
- `last_cursor`
- `error`

The Python package must define the exact Snake Case prop contract and generate the matching browser props. `setProps` must remain internal to the React component. Raw messages, line arrays, and parsed payload collections must not be Dash props.

Python package responsibilities:

- Generate/export Dash component assets.
- Format SSE frames and heartbeats.
- Parse resume cursors.
- Validate component configuration where practical.
- Provide framework-neutral helpers only; framework adapters belong in examples or later packages.

---

## 5. Phased Implementation Plan

### Implementation Status

- **Phase 0 — Implemented:** Dash/React bundle, Python wrapper, demo, CI, security, releases, and docs.
- **Phase 1A — Implemented at MVP core level:** Ring buffer, NDJSON/SSE framing, Fetch SSE, cursor resume,
  throttled bridge, and focused boundary/overflow tests.
- **Phase 1B — Implemented at MVP core level:** Fixed-row bounded virtualization, pause controls,
  follow/filter behavior, ANSI sanitization, and the ring/codec benchmark gate.
- **Phase 2 — Implemented:** OTel metric/trace adapters, CSV codec, StreamTable, StreamSparkline,
  and raw/base64/length-prefixed binary primitives.
- **Phase 3 — Implemented at adapter level:** WebSocket, polling, Redis Stream source, file-tail cursor
  source, and length-prefixed binary framing. Arrow/MessagePack-specific decoders and WebSocket filter
  control remain format/runtime integrations.

### Phase 0 — Packaging & Component Harness (`v0.1.0-alpha`)

- **Goal:** Establish a reproducible Dash/React build before adding features.
- **Deliverables:**
  1. Dash component wrapper and generated asset pipeline.
  2. Python and npm lock/dependency setup.
  3. Minimal `LogStream` demo with a working Dash callback.
  4. TypeScript and React build/typecheck scripts.
  5. CI for Python, npm, and packaging.
- **Exit criteria:** A clean checkout installs dependencies, builds assets, and renders the demo with no raw stream messages crossing Dash props.

### Phase 1A — Core Hot Path (`v0.1.0-beta`)

- **Goal:** Implement bounded ingestion for SSE/NDJSON.
- **Deliverables:**
  1. `StreamEnvelope<T>`, `StreamStats`, transport and codec interfaces.
  2. `RingBuffer` with the exact item/byte/policy contract in section 3.1.
  3. Boundary-safe UTF-8 and NDJSON framing.
  4. Fetch SSE transport with custom headers and `Last-Event-ID`.
  5. Coalesced/throttled Dash bridge.
- **Tests:** Split UTF-8 and NDJSON boundaries; malformed line quarantine; item and byte overflow; all overflow policies; heartbeat/retry/backoff logic.
- **Exit criteria:** 10k NDJSON envelopes/sec on the benchmark profile with bounded memory and at most 2 bridge callback invocations/sec.

### Phase 1B — Production Log Viewer (`v0.1.0`)

- **Goal:** Deliver a usable, bounded log viewer.
- **Deliverables:**
  1. Virtualized or bounded-DOM log list.
  2. Pause-on-scroll and jump-to-latest behavior.
  3. Client-side text/regex filtering.
  4. Text and ANSI rendering with escaping/sanitization.
  5. Explicit status, pause, resume, and close controls.
  6. Framework-agnostic SSE heartbeat and cursor helpers.
- **Tests:** Component interaction tests, XSS/unsafe ANSI tests, pause filtering, reconnect/cursor tests, and callback cadence tests.
- **Exit criteria:** Core MVP is installable, documented, benchmarked, and has no known raw-message callback path.

### Phase 2 — Telemetry & Structured Views (`v0.2.0`)

- **Goal:** Add first-class metric, trace, CSV, and tabular telemetry streams.
- **Deliverables:**
  1. OpenTelemetry-aligned metric and trace envelope adapters.
  2. Virtualized `StreamTable` for NDJSON/CSV rows.
  3. Bounded rolling `StreamSparkline`.
  4. Optional Web Worker offload for JSON, CSV, and binary decoding.
- **Tests:** Chunk-boundary and overflow tests for every added codec; worker failure/cleanup tests.
- **Exit criteria:** 60 FPS UI responsiveness while decoding 5 MB/s NDJSON/metric streams on the benchmark profile.

### Phase 3 — Ecosystem & Scale (`v0.3.0`)

- **Goal:** Add fallback transports and high-throughput server integration.
- **Deliverables:**
  1. WebSocket and offset-polling transports.
  2. Text, ANSI, raw/base64, Arrow, and MessagePack codecs as validated modules.
  3. Optional Python Redis, Kafka/NATS, and file-tail adapters.
  4. Bidirectional WebSocket filter control.
  5. Versioned docs and runnable demo gallery.
- **Exit criteria:** Transport parity tests, cursor/resume parity, adapter integration tests, and reproducible benchmark reports.

---

## 6. Required Test and Benchmark Matrix

Every codec and ring-buffer change must include:

- Boundary-split chunk tests.
- Empty, partial, malformed, and oversized frame tests.
- Item-overflow and byte-overflow eviction tests.
- Cumulative drop and parse-error counter tests.

Additional required coverage:

- SSE multiline data, comments, heartbeat, `retry`, `id`, CRLF, and split UTF-8.
- Reconnect retryable/fatal classification and backoff/jitter bounds.
- Transport close and timeout cleanup.
- Component unmount/reconnect behavior.
- Dash callback count and throttle coalescing.
- Browser rendering, filtering, follow-scroll, pause, and ANSI escaping.
- Flask, FastAPI/Starlette, and ASGI SSE-format integration examples where applicable.

Benchmarks should use Playwright and a deterministic fixture producer:

- Warm up for at least 10 seconds.
- Run for at least 60 seconds.
- Test 1k, 10k, and 50k logical events/sec.
- Record heap growth, p95/p99 frame time, callback count, dropped count, parse errors, and throughput.
- Record browser/OS/CPU/RAM versions and Dash/React versions.
- Publish machine-readable JSON results and a short Markdown summary.
- Mark exit criteria as pass/fail against the benchmark profile, not as ad hoc measurements.
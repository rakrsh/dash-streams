# Implementation Plan — `dash-streams`

## Phase 0: Packaging & Component Harness (`v0.1.0-alpha`)
- Dash/React component asset pipeline and Python wrapper.
- Reproducible npm/Python dependency setup and CI.
- Minimal working `LogStream` demo.
- **Exit Criteria:** Clean checkout builds assets and renders the demo without raw stream messages crossing Dash props.

## Phase 1A: Core Hot Path (`v0.1.0-beta`)
- Implement `StreamEnvelope`, transport/codec interfaces, ring buffer, boundary-safe NDJSON, Fetch SSE, and the throttled Dash bridge.
- Define and test item/byte overflow behavior for `drop-oldest`, `sample`, and `pause-upstream`.
- **Exit Criteria:** 10k NDJSON envelopes/sec on the benchmark profile with bounded memory and at most 2 bridge callback invocations/sec.

## Phase 1B: Production Log Viewer (`v0.1.0`)
- Add virtualized/bounded-DOM rendering, filter/search, pause-on-scroll, jump-to-latest, ANSI sanitization, status controls, and SSE cursor helpers.
- **Exit Criteria:** Installable, documented, benchmarked MVP with no raw-message callback path.

## Phase 2: Telemetry & Structured Views (`v0.2.0`)
- OpenTelemetry-aligned metric/trace envelopes.
- Virtualized `StreamTable` for NDJSON/CSV.
- Bounded rolling `StreamSparkline`.
- Optional Web Worker offload for JSON/CSV/binary decoding.
- Boundary-split and overflow tests for every added codec.
- **Exit Criteria:** 60 FPS UI responsiveness while decoding 5 MB/s NDJSON/metric streams on the benchmark profile.

## Phase 3: Ecosystem & Scale (`v0.3.0`)
- WebSocket and offset-polling transports.
- Arrow, MessagePack, raw/base64, text, and ANSI codecs.
- Optional Redis/Kafka/NATS/file-tail Python adapters.
- Bidirectional WebSocket filter control.
- Transport, cursor/resume, integration, and benchmark tests.

## Ring-Buffer Contract
- Enforce both `maxItems` and `maxBytes` as hard limits.
- `drop-oldest`: evict oldest data until incoming data fits.
- `sample`: deterministically sample overflow data without exceeding limits.
- `pause-upstream`: reject ingress and report backpressure to the transport owner.
- `dropped` counts rejected/evicted envelopes; `received` counts codec output before buffering.

## Test and Benchmark Requirements
- Every codec and ring-buffer change requires boundary-split, malformed/oversized-frame, item-overflow, and byte-overflow tests.
- Required transport tests include CRLF/multiline SSE, split UTF-8, retry/fatal classification, jitter bounds, heartbeat timeout, close cleanup, and resume cursors.
- Benchmarks use Playwright and a deterministic fixture, with warmup and at least 60 seconds of measurement.
- Publish throughput, heap growth, frame-time percentiles, callback count, dropped count, parse errors, and environment metadata.

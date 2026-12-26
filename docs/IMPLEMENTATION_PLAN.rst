Implementation Plan
===================

Phase 0: Packaging and Component Harness
----------------------------------------

* Dash/React component asset pipeline and Python wrapper
* Reproducible npm/Python dependency setup and CI
* Minimal working ``LogStream`` demo
* Clean checkout builds assets and renders the demo without raw stream messages crossing Dash props

Phase 1A: Core Hot Path
-----------------------

* Implement ``StreamEnvelope``, transport and codec interfaces
* Implement bounded ring buffering
* Add boundary-safe NDJSON and Fetch SSE
* Add throttled Dash bridge updates

Phase 1B: Production Log Viewer
-------------------------------

* Virtualized or bounded-DOM rendering
* Filter/search and pause-on-scroll
* Jump-to-latest behavior
* ANSI sanitization and status controls

Phase 2: Telemetry and Structured Views
---------------------------------------

* OpenTelemetry-aligned metric and trace envelopes
* Virtualized table for NDJSON and CSV streams
* Bounded rolling metric view
* Optional Web Worker offload

Phase 3: Ecosystem and Scale
----------------------------

* WebSocket and offset-polling transports
* Arrow, MessagePack, raw/base64, text, and ANSI codecs
* Redis, Kafka/NATS, and file-tail adapters
* Bidirectional WebSocket filter control

Ring-Buffer Contract
--------------------

* Enforce both ``maxItems`` and ``maxBytes`` as hard limits.
* ``drop-oldest`` evicts oldest data until incoming data fits.
* ``sample`` deterministically samples overflow data.
* ``pause-upstream`` rejects ingress and reports backpressure.
* ``dropped`` counts rejected or evicted envelopes.

Test and Benchmark Requirements
-------------------------------

Every codec and ring-buffer change requires boundary-split, malformed-frame,
oversized-frame, item-overflow, and byte-overflow tests.

Transport tests cover SSE framing, split UTF-8, retry/fatal classification, jitter,
heartbeat timeout, close cleanup, and resume cursors.

Current Status
--------------

Phase 0 and the MVP core are implemented. Fixed-row bounded virtualization, pause/resume
controls, and ANSI sanitization are part of the log viewer.

Phase 2 is implemented with CSV/NDJSON structured tables, bounded sparkline views, OTel metric
and trace envelope adapters, and binary framing primitives.

Phase 3 is implemented at the transport and server-adapter layer with WebSocket, offset polling,
length-prefixed/binary framing, Redis Stream, Kafka, NATS, and file-tail cursor support.
Apache Arrow IPC and MessagePack decode support are included, and WebSocket supports JSON control
messages for dynamic server-side filters.

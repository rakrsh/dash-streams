Architecture
============

Design Philosophy
-----------------

Plotly Dash callbacks are stateless HTTP request/response cycles. Feeding high-frequency logs
or telemetry directly into Dash callbacks causes worker starvation, browser DOM bloat, and
serialization overhead. ``dash-streams`` isolates the hot path in the browser's JavaScript
runtime and exposes only throttled control and telemetry state to Python callbacks.

Four-Layer Pipeline
-------------------

The transport adapter delivers raw chunks to the codec and framing pipeline. The codec emits
normalized stream envelopes into a bounded ring buffer. The ring buffer feeds a virtualized
render view and a throttled Dash bridge.

* Transport: SSE, WebSocket, Fetch Stream, or polling
* Codec: Text, ANSI, NDJSON, CSV, raw/base64, and binary framing
* Buffer: Item and byte limits with backpressure policies
* Views: Virtualized list, table, sparklines, and Dash status updates

Connection State Machine
------------------------

The connection state is ``idle``, ``connecting``, ``streaming``, ``reconnecting``,
``paused``, ``error``, or ``closed``.

* ``streaming`` may enter ``paused`` for user pause or upstream backpressure.
* ``streaming`` or ``connecting`` may enter ``reconnecting`` after a retryable disconnect.
* Retry exhaustion or fatal authentication/status responses enter ``error``.
* ``closed`` is the final state after explicit close or unmount.

Multi-Worker Server Reality
---------------------------

Gunicorn and Uvicorn workers do not share in-memory Python queues. The Python SSE helpers
remain transport-agnostic. Production deployments should use Redis Streams, Kafka, NATS,
or offset-based file tailing keyed by ``stream_id``.

Example Gunicorn deployment:

.. code-block:: bash

   gunicorn --workers 4 --bind 0.0.0.0:8050 myapp:create_app()

Example Uvicorn deployment with ASGI-compatible Dash/Flask adapters:

.. code-block:: bash

   uvicorn myapp.asgi:app --host 0.0.0.0 --port 8050 --workers 4

SSE connections may be routed to any worker. For resumable delivery, the stream producer
must persist frame IDs externally and return frames after ``Last-Event-ID``. Do not rely on
Python lists, queues, or process-local dictionaries for fan-out across workers or restarts.

Container deployment
--------------------

The repository ships a Linux container image with two Gunicorn workers. The image exposes
the weather observatory on port 8055 and provides ``/health`` for liveness probes.

.. code-block:: bash

   docker build -t dash-streams:local .
   docker run --rm -p 8055:8055 dash-streams:local

Configure reverse proxies and load balancers to keep SSE responses streaming:

* Set ``X-Accel-Buffering: no`` for NGINX.
* Disable response buffering in CDN or API-gateway layers.
* Preserve HTTP keep-alive and streaming ``text/event-stream`` headers.
* Forward ``Last-Event-ID`` on reconnect requests.

Binary and Control Extensions
-----------------------------

Apache Arrow IPC and MessagePack codecs use the shared length-prefix and ring-buffer contracts.
The WebSocket adapter exposes ``sendControl()`` for dynamic filter updates. The Python package also
provides cursor-oriented Redis, Kafka, NATS, and file-tail source adapters.

Telemetry, File, and Download Scenarios
---------------------------------------

The integration demo emits SDK-produced OpenTelemetry metrics and traces alongside:

* split and malformed NDJSON frames,
* OTLP gauge, sum, histogram, resource, scope, metric, and span structures,
* byte-range file streaming with 206 and 416 responses,
* unknown-size generated downloads,
* known-size native downloads,
* download retries, cancellation, HTTP 404/410, and invalid descriptors,
* ``dash-downloader`` descriptors that keep file bytes outside Dash callback JSON.

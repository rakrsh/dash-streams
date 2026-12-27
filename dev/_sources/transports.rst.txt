Transports
==========

Fetch SSE
---------

Fetch SSE supports custom headers, which is required for authenticated streams.
The browser sends the last resume cursor in ``Last-Event-ID``.

.. code-block:: python

   LogStream(
       id="logs",
       url="/stream/logs",
       headers={"Authorization": "Bearer <short-lived-ticket>"},
       close_on_done=True,
   )

WebSocket
---------

WebSocket transport supports text and binary messages and optional control frames.

.. code-block:: python

   from dash_streams import WebSocketTransport

   transport = WebSocketTransport()
   transport.connect(
       {"url": "wss://example.test/weather"},
       {
           "onChunk": lambda chunk, cursor=None: print(chunk),
           "onStatus": lambda status, error=None: print(status, error),
       },
   )

Unexpected disconnects use bounded exponential backoff with jitter. The transport
preserves the latest JSON ``cursor``, ``lastCursor``, or ``last_cursor`` value and
restores queued control frames after a successful reconnect.

Polling
-------

Polling transport appends ``cursor`` and reads the optional ``X-Stream-Cursor`` or
``Last-Event-ID`` response header.

Multi-worker deployment
-----------------------

SSE cursor state belongs to the browser and the external stream source. Gunicorn and
Uvicorn may distribute reconnects across workers, so worker-local queues are not a
durable resume mechanism. Use Redis Streams consumer offsets, Kafka partitions, NATS
JetStream sequences, or offset-based file tailing for cross-worker delivery.

Backpressure
------------

``drop-oldest`` keeps the newest bounded data.
``sample`` deterministically retains a portion of overflow frames.
``pause-upstream`` rejects ingress and pauses transport delivery until capacity returns.

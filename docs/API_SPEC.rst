Component API Spec
==================

``StreamClient`` (Headless)
---------------------------

.. list-table::
   :header-rows: 1
   :widths: 20 20 15 45

   * - Prop
     - Type
     - Default
     - Description
   * - ``id``
     - ``string``
     - required
     - Dash component ID
   * - ``url``
     - ``string``
     - required
     - Stream endpoint URL
   * - ``transport``
     - ``sse | websocket | fetch | polling``
     - ``sse``
     - Transport protocol
   * - ``format``
     - ``text | ansi | ndjson | raw``
     - ``text``
     - Payload codec
   * - ``headers``
     - ``Record<string, string>``
     - ``{}``
     - Auth/custom headers for fetch or SSE
   * - ``max_items``
     - ``number``
     - ``5000``
     - Max envelopes retained in the ring buffer
   * - ``max_bytes``
     - ``number``
     - ``10485760``
     - Max approximate byte budget
   * - ``overflow_policy``
     - ``drop-oldest | sample | pause-upstream``
     - ``drop-oldest``
     - Backpressure policy
   * - ``paused``
     - ``boolean``
     - ``false``
     - Pause or resume stream ingestion
   * - ``throttle_ms``
     - ``number``
     - ``500``
     - Interval for emitting telemetry to Dash
   * - ``status`` (out)
     - ``StreamStatus``
     - ``idle``
     - Current connection state
   * - ``stats`` (out)
     - ``StreamStats``
     - ``{}``
     - Received, dropped, parse error, byte, and buffer counts
   * - ``last_cursor`` (out)
     - ``string | null``
     - ``null``
     - Last resume token or ``Last-Event-ID``

``LogStream`` (Visual Viewer)
-----------------------------

``LogStream`` inherits the connection and buffer props from ``StreamClient``:

* ``height``: CSS height, default ``"400px"``
* ``row_height``: Fixed row height in pixels, default ``18``
* ``format``: ``text``, ``ansi``, or ``ndjson``
* ``follow``: Auto-scroll to the latest item
* ``filter``: Client-side substring or regex filter
* ``levelFilter``: Severity values such as ``INFO``, ``WARN``, and ``ERROR``

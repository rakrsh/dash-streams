dash-streams
============

Browser-side streaming components for Plotly Dash.

``dash-streams`` keeps high-frequency ingestion, framing, ring buffering, and rendering in
TypeScript. Dash callbacks receive only throttled connection status, statistics, and cursor
updates.

Quick start
-----------

.. code-block:: python

   from dash_streams import LogStream

   stream = LogStream(
       id="logs",
       url="/stream/logs",
       format="ndjson",
       max_items=5000,
       max_bytes=10 * 1024 * 1024,
       overflow_policy="drop-oldest",
       throttle_ms=500,
   )

Security model
--------------

* Send authentication headers through the browser transport.
* Never place bearer tokens in stream URLs.
* Render log content as escaped text or sanitized ANSI content.
* Keep raw stream messages out of Dash callback props.

Demo
----

Run the included Flask/Dash example:

.. code-block:: powershell

   uv run --extra dev python examples/app_sse_demo.py

Reference
---------

.. toctree::
   :maxdepth: 2

   api
   architecture
   implementation_plan
   installation
   quickstart
   examples
   transports
   telemetry
   downloads

Quickstart
==========

Log stream
----------

.. code-block:: python

   from dash import Dash
   from dash_streams import LogStream

   app = Dash(__name__)
   app.layout = LogStream(
       id="weather-log",
       url="/stream/weather",
       format="ndjson",
       max_items=5000,
       max_bytes=10 * 1024 * 1024,
       overflow_policy="drop-oldest",
       throttle_ms=500,
   )

SSE producer
------------

.. code-block:: python

   from flask import Response
   from dash_streams import SseEvent, format_sse

   @app.server.route("/stream/weather")
   def stream_weather():
       def generate():
           yield format_sse(
               SseEvent(
                   id="1",
                   event="metric",
                   data={"station": "pune", "temp_c": 31.1},
               )
           )

       return Response(generate(), mimetype="text/event-stream")

Theme switching
---------------

.. code-block:: python

   LogStream(
       id="logs",
       url="/stream/logs",
       format="ndjson",
       className="app-stream",
       color_scheme="dark",
       theme={
           "background": "#0f172a",
           "foreground": "#e2e8f0",
           "border": "#334155",
           "accent": "#38bdf8",
       },
   )

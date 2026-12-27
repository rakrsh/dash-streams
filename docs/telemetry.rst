OpenTelemetry
=============

Simplified metric payload
-------------------------

.. code-block:: json

   {
     "name": "app.request.duration",
     "value": 31.1,
     "unit": "ms",
     "attributes": {"station": "pune"}
   }

Simplified trace payload
------------------------

.. code-block:: json

   {
     "traceId": "7f...",
     "spanId": "a2...",
     "name": "GET /weather",
     "status": "OK",
     "durationMs": 42.5
   }

OTLP JSON
---------

Use ``fromOtlpJson`` for OTLP metric payloads and ``fromOtlpTraceJson`` for OTLP trace payloads.

.. code-block:: python

   from dash_streams import fromOtlpJson, fromOtlpTraceJson

   metric_envelopes = fromOtlpJson(otlp_payload)
   trace_envelopes = fromOtlpTraceJson(otlp_payload)

Weather suite
-------------

The weather demo provides:

* live Open-Meteo fallback data;
* metric and trace SSE streams;
* split and malformed NDJSON frames;
* range-aware file transfer;
* generated and native downloads;
* all four component themes.

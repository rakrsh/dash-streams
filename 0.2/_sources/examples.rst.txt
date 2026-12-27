Examples
========

Weather observatory demo
------------------------

.. raw:: html

   <video controls preload="metadata"
          poster="../_static/weather-demo.png"
          style="width:100%;max-width:900px;border-radius:12px;border:1px solid #dbe4ef;">
     <source src="../_static/weather-demo.webm" type="video/webm">
     Your browser does not support WebM video.
   </video>

.. image:: _static/weather-architecture.svg
   :alt: Weather observatory architecture
   :align: center
   :width: 100%

Weather observatory
-------------------

``examples/app.py`` combines Open-Meteo, OpenLayers, EChartsX, Downloader, and LogStream
into a complete observability suite.

.. code-block:: bash

   $env:WEATHER_PORT = "8055"
   uv run --extra ecosystem python examples/app.py

Core stream bench
-----------------

``examples/app_streams_demo.py`` demonstrates:

* normal SSE;
* firehose burst;
* malformed JSON quarantine;
* heartbeats;
* disconnect and cursor resume.

Downloader bench
----------------

``examples/app_downloader_demo.py`` demonstrates:

* small and large files;
* Unicode filenames;
* empty files;
* HTTP 500 error recovery;
* generated streaming data.

EChartsX bench
--------------

``examples/app_echartsx_demo.py`` demonstrates:

* themes;
* dense NumPy series;
* PNG/SVG export;
* empty and extreme-value edge cases.

OpenLayers bench
----------------

``examples/app_openlayers_demo.py`` demonstrates:

* normal and dense GeoJSON;
* empty FeatureCollections;
* out-of-bounds coordinates;
* null geometry;
* Unicode and XSS-like property text.

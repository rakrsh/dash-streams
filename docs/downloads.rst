Downloads
=========

The `dash-downloader` integration keeps file bytes outside Dash callback JSON.

.. code-block:: python

   from dash_downloader import DownloadManager, DownloaderConfig

   downloads = DownloadManager(
       DownloaderConfig(secret_key="persistent-secret-at-least-32-bytes"),
       local_root="./exports",
   )

   descriptor = downloads.stream_file(
       "report.csv",
       filename="weather-report.csv",
   )

Modes
-----

* ``stream`` reports progress and buffers the transfer in the browser.
* ``native`` hands the download to the browser without byte-level progress.
* ``auto`` streams small/unknown-size transfers and uses native mode for large known files.

Descriptor fields
-----------------

* ``url``: signed or authorized download URL;
* ``filename``: browser save name;
* ``request_id``: unique operation identifier;
* ``size_bytes``: optional known content length;
* ``mode``: optional per-request mode.

"""Dash demo covering telemetry, file streams, downloads, and dash-downloader."""

from __future__ import annotations

import os
import secrets
import time
from pathlib import Path

from dash import Dash, Input, Output, callback, html
from dash_downloader import Downloader, DownloaderConfig, DownloadManager
from dash_downloader.adapters.flask import create_blueprint
from flask import Response, request, send_file

from dash_streams import (
    LogStream,
    SseEvent,
    StreamSparkline,
    StreamTable,
    format_sse,
)

try:
    from .otel_emitter import OTelScenarioEmitter
except ImportError:
    from otel_emitter import OTelScenarioEmitter

app = Dash(__name__)
server = app.server
otel_emitter = OTelScenarioEmitter()

EXPORT_DIR = Path(__file__).with_name("exports")
EXPORT_DIR.mkdir(exist_ok=True)
(EXPORT_DIR / "report.csv").write_text("id,name,amount\n1,alpha,10\n2,beta,20\n", encoding="utf-8")
(EXPORT_DIR / "large.bin").write_bytes(b"\x00\x01\x02\x03" * 131072)

secret = os.environ.get("DASH_DOWNLOADER_SECRET")
if not secret:
    secret = secrets.token_urlsafe(48)
    os.environ["DASH_DOWNLOADER_SECRET"] = secret

downloads = DownloadManager(
    DownloaderConfig(secret_key=secret),
    local_root=EXPORT_DIR,
)
server.register_blueprint(create_blueprint(downloads))


@server.route("/telemetry/metrics")
def telemetry_metrics() -> Response:
    def generate():
        for index in range(300):
            status = "500" if index % 11 == 0 else "200"
            otel_emitter.record_request(12.5 + (index % 20), status)
            yield format_sse(
                SseEvent(
                    id=f"metric-{index}",
                    event="metric",
                    data={
                        "name": "app.request.duration",
                        "value": 12.5 + (index % 20),
                        "unit": "ms",
                        "ts": int(time.time() * 1000),
                        "kind": "metric",
                        "attributes": {"scenario": "demo", "request": str(index)},
                    },
                )
            )
            time.sleep(0.1)

    return Response(generate(), mimetype="text/event-stream")


@server.route("/telemetry/traces")
def telemetry_traces() -> Response:
    def generate():
        for index in range(120):
            status = "ERROR" if index % 11 == 0 else "OK"
            span = otel_emitter.create_span(
                "GET /telemetry",
                5 + (index % 37),
                status,
            )
            yield format_sse(
                SseEvent(
                    id=f"trace-{index}",
                    event="trace",
                    data=span,
                )
            )
            time.sleep(0.15)

    return Response(generate(), mimetype="text/event-stream")


@server.route("/stream/file")
def stream_file() -> Response:
    path = EXPORT_DIR / "large.bin"
    range_header = request.headers.get("Range")
    if range_header and range_header.startswith("bytes="):
        try:
            start_text, end_text = range_header.removeprefix("bytes=").split("-", 1)
            start = int(start_text)
            end = int(end_text) if end_text else path.stat().st_size - 1
        except (ValueError, AttributeError):
            return Response("invalid range", status=416)
        end = min(end, path.stat().st_size - 1)
        if start >= path.stat().st_size or start > end:
            return Response("range not satisfiable", status=416)
        data = path.read_bytes()[start : end + 1]
        response = Response(data, status=206, mimetype="application/octet-stream")
        response.headers["Content-Range"] = f"bytes {start}-{end}/{path.stat().st_size}"
        response.headers["Accept-Ranges"] = "bytes"
        return response
    if range_header:
        return Response(path.read_bytes(), mimetype="application/octet-stream")
    return send_file(path, mimetype="application/octet-stream", as_attachment=False)


@server.route("/downloads/report")
def download_report() -> dict[str, object]:
    return downloads.stream_file("report.csv", filename="report.csv")


@server.route("/downloads/generator")
def download_generator() -> dict[str, object]:
    def chunks():
        for index in range(100):
            yield f"{index},{secrets.token_hex(8)}\n".encode()

    return downloads.stream_generator(chunks, filename="generated.csv")


@server.route("/downloads/native")
def download_native() -> dict[str, object]:
    descriptor = downloads.stream_file("large.bin", filename="large.bin")
    descriptor["mode"] = "native"
    return descriptor


app.layout = html.Div(
    [
        html.H2("dash-streams telemetry and download scenarios"),
        html.Button("Download report", id="download-report"),
        html.Button("Download generated CSV", id="download-generator"),
        html.Button("Download native archive", id="download-native"),
        StreamSparkline(
            id="telemetry-sparkline",
            url="/telemetry/metrics",
            max_points=200,
        ),
        StreamTable(
            id="trace-table",
            url="/telemetry/traces",
            format="ndjson",
            max_items=120,
        ),
        LogStream(
            id="file-log",
            url="/stream/file",
            format="raw",
            max_items=100,
            max_bytes=1024 * 1024,
        ),
        Downloader(id="downloader"),
    ]
)


@callback(
    Output("downloader", "download"),
    Input("download-report", "n_clicks"),
    prevent_initial_call=True,
)
def prepare_report(_: int | None) -> dict[str, object]:
    return downloads.stream_file("report.csv", filename="report.csv")


@callback(
    Output("downloader", "download"),
    Input("download-generator", "n_clicks"),
    prevent_initial_call=True,
)
def prepare_generator(_: int | None) -> dict[str, object]:
    def chunks():
        for index in range(100):
            yield f"{index},{secrets.token_hex(8)}\n".encode()

    return downloads.stream_generator(chunks, filename="generated.csv")


@callback(
    Output("downloader", "download"),
    Input("download-native", "n_clicks"),
    prevent_initial_call=True,
)
def prepare_native(_: int | None) -> dict[str, object]:
    descriptor = downloads.stream_file("large.bin", filename="large.bin")
    descriptor["mode"] = "native"
    return descriptor


if __name__ == "__main__":
    app.run(debug=True)

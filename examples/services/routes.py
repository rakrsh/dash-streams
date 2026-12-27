"""Flask routes powering dash-downloader exports and dash-streams SSE telemetry."""

from __future__ import annotations

import csv
import io
import json
import time

from flask import Response, abort, request, stream_with_context

try:
    from services.weather_client import fetch_weather
except ImportError:
    from .weather_client import fetch_weather

try:
    from dash_streams import SseEvent, format_sse
    from dash_streams.sse import format_heartbeat, parse_last_event_id

    HAS_STREAMS = True
except ImportError:
    HAS_STREAMS = False

    def format_heartbeat(comment: str = "keepalive") -> str:
        return f": {comment}\n\n"

    def parse_last_event_id(headers: dict, query: dict) -> str:
        return str(headers.get("Last-Event-ID") or query.get("cursor") or "0")


def _sse_frame(event_id: str, event: str, payload: dict | str) -> str:
    if HAS_STREAMS:
        return format_sse(SseEvent(id=event_id, event=event, data=payload))
    raw = payload if isinstance(payload, str) else json.dumps(payload, separators=(",", ":"))
    return f"id: {event_id}\nevent: {event}\ndata: {raw}\n\n"


def register_routes(server) -> None:
    @server.route("/api/weather/export.csv")
    def export_csv() -> Response:
        station = request.args.get("station", "pune")
        days = min(7, max(1, int(request.args.get("days", "2") or "2")))
        payload = fetch_weather(station, forecast_days=days)
        hourly = payload.get("hourly", {})
        times = hourly.get("time", [])
        temps = hourly.get("temperature_2m", [])
        humidity = hourly.get("relative_humidity_2m", [])
        wind = hourly.get("wind_speed_10m", [])

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["timestamp", "station", "temp_c", "humidity_pct", "wind_kmh", "source"])
        for i, ts in enumerate(times):
            writer.writerow(
                [
                    ts,
                    station,
                    temps[i] if i < len(temps) else "",
                    humidity[i] if i < len(humidity) else "",
                    wind[i] if i < len(wind) else "",
                    payload.get("source", ""),
                ]
            )
        return Response(
            buf.getvalue(),
            mimetype="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{station}_weather_{days}d.csv"'
            },
        )

    @server.route("/api/weather/export.ndjson")
    def export_ndjson() -> Response:
        station = request.args.get("station", "pune")
        payload = fetch_weather(station, forecast_days=1)
        hourly = payload.get("hourly", {})
        times = hourly.get("time", [])
        temps = hourly.get("temperature_2m", [])

        def generate():
            for i, ts in enumerate(times):
                row = {
                    "ts": ts,
                    "station": station,
                    "kind": "metric",
                    "temp_c": temps[i] if i < len(temps) else None,
                }
                yield json.dumps(row) + "\n"

        return Response(
            stream_with_context(generate()),
            mimetype="application/x-ndjson",
            headers={"Content-Disposition": f'attachment; filename="{station}_telemetry.ndjson"'},
        )

    @server.route("/api/weather/export-large.bin")
    def export_large_bin() -> Response:
        chunk = b"WEATHER-TELEMETRY-CHUNK-0123456789ABCDEF" * 1638  # ~64 KB
        total_chunks = 400  # ~25 MB

        def generate():
            for _ in range(total_chunks):
                yield chunk

        return Response(
            stream_with_context(generate()),
            mimetype="application/octet-stream",
            headers={
                "Content-Disposition": 'attachment; filename="weather_stream_25mb.bin"',
                "Content-Length": str(len(chunk) * total_chunks),
            },
        )

    @server.route("/api/weather/export-unicode.txt")
    def export_unicode() -> Response:
        return Response(
            "Weather Report — पुणे / Bhubaneswar 🚀\n",
            mimetype="text/plain; charset=utf-8",
            headers={
                "Content-Disposition": (
                    "attachment; filename*=UTF-8''weather-%E0%A4%AA%E0%A5%81%E0%A4%A3%E0%A5%87.txt"
                )
            },
        )

    @server.route("/api/weather/export-empty.bin")
    def export_empty() -> Response:
        return Response(
            b"",
            mimetype="application/octet-stream",
            headers={"Content-Disposition": 'attachment; filename="empty_telemetry.bin"'},
        )

    @server.route("/api/weather/export-500")
    def export_500() -> Response:
        abort(500, description="Simulated upstream 500 failure for dash-downloader recovery test")

    @server.route("/stream/weather")
    def stream_weather() -> Response:
        station = request.args.get("station", "pune")
        mode = request.args.get("mode", "normal")
        cursor_value = parse_last_event_id(request.headers, request.args) or "0"
        cursor = int(cursor_value) if cursor_value.isdigit() else 0

        def generate():
            base = fetch_weather(station, forecast_days=1)
            temps = base.get("hourly", {}).get("temperature_2m", [25.0])
            humidity = base.get("hourly", {}).get("relative_humidity_2m", [65])

            if mode == "malformed":
                yield _sse_frame(
                    "1", "log", {"kind": "log", "severity": "INFO", "msg": "station handshake ok"}
                )
                yield "id: 2\nevent: log\ndata: {corrupt-json-frame\n\n"
                yield format_heartbeat("keepalive-proxy")
                yield _sse_frame(
                    "3", "metric", {"kind": "metric", "station": station, "temp_c": temps[0]}
                )
                return

            if mode == "disconnect":
                for step in range(1, 4):
                    seq = cursor + step
                    yield _sse_frame(
                        str(seq),
                        "metric",
                        {
                            "ts": int(time.time() * 1000),
                            "kind": "metric",
                            "station": station,
                            "seq": seq,
                            "temp_c": temps[seq % len(temps)],
                        },
                    )
                    time.sleep(0.25)
                return

            limit = 2000 if mode == "firehose" else 120
            sleep_s = 0.0 if mode == "firehose" else 0.4
            for step in range(1, limit + 1):
                seq = cursor + step
                idx = seq % len(temps)
                yield _sse_frame(
                    str(seq),
                    "metric",
                    {
                        "ts": int(time.time() * 1000),
                        "kind": "metric",
                        "station": station,
                        "seq": seq,
                        "temp_c": temps[idx],
                        "humidity_pct": humidity[idx % len(humidity)],
                        "source": base.get("source", "open-meteo"),
                    },
                )
                if sleep_s:
                    time.sleep(sleep_s)

        return Response(stream_with_context(generate()), mimetype="text/event-stream")

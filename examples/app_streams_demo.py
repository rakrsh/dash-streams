"""Standalone test app for dash-streams transport and fault scenarios."""

from __future__ import annotations

import json
import time

from dash import Dash, Input, Output, dcc, html
from flask import Response, request

try:
    from dash_streams import LogStream, SseEvent, format_sse
    from dash_streams.sse import format_heartbeat

    HAS_STREAMS = True
except ImportError:
    HAS_STREAMS = False

    def format_sse_fallback(
        data: str, event: str | None = None, event_id: str | None = None
    ) -> str:
        lines = []
        if event_id:
            lines.append(f"id: {event_id}")
        if event:
            lines.append(f"event: {event}")
        lines.append(f"data: {data}")
        return "\n".join(lines) + "\n\n"


def _emit(event_id: str, event: str, payload) -> str:
    if HAS_STREAMS:
        return format_sse(SseEvent(id=event_id, event=event, data=payload))
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    return format_sse_fallback(raw, event=event, event_id=event_id)


def register_routes(server) -> None:
    @server.route("/stream/logs")
    def stream_logs() -> Response:
        cursor = int(request.headers.get("Last-Event-ID", "0") or "0")

        def generate():
            for i in range(cursor + 1, cursor + 200):
                yield _emit(
                    str(i),
                    "log",
                    {
                        "ts": int(time.time() * 1000),
                        "kind": "log",
                        "severity": "INFO",
                        "msg": f"log line {i}",
                    },
                )
                time.sleep(0.1)

        return Response(generate(), mimetype="text/event-stream")

    @server.route("/stream/firehose")
    def stream_firehose() -> Response:
        # High-frequency burst (no sleep) to stress ring buffer & overflowPolicy.
        def generate():
            for i in range(1, 5000):
                yield _emit(
                    str(i),
                    "metric",
                    {"ts": int(time.time() * 1000), "kind": "metric", "seq": i, "cpu": (i % 100)},
                )

        return Response(generate(), mimetype="text/event-stream")

    @server.route("/stream/malformed")
    def stream_malformed() -> Response:
        # Mixes valid NDJSON, broken JSON, and heartbeats to verify parseErrors quarantine.
        def generate():
            yield _emit("1", "log", {"kind": "log", "msg": "valid event 1"})
            yield "id: 2\nevent: log\ndata: {broken-json\n\n"
            yield (format_heartbeat() if HAS_STREAMS else ": keepalive\n\n")
            yield _emit("3", "log", {"kind": "log", "msg": "valid event after error"})

        return Response(generate(), mimetype="text/event-stream")

    @server.route("/stream/disconnect")
    def stream_disconnect() -> Response:
        # Drops after 3 events to test exponential backoff + Last-Event-ID resume.
        cursor = int(request.headers.get("Last-Event-ID", "0") or "0")

        def generate():
            for i in range(cursor + 1, cursor + 4):
                yield _emit(str(i), "log", {"kind": "log", "msg": f"before drop #{i}"})
                time.sleep(0.2)

        return Response(generate(), mimetype="text/event-stream")


def build_layout() -> html.Div:
    status_badge = (
        html.Span("dash-streams loaded", style={"color": "#16a34a", "fontWeight": 600})
        if HAS_STREAMS
        else html.Span(
            "dash-streams not installed (SSE test endpoints are live using fallback formatter)",
            style={"color": "#d97706", "fontWeight": 600},
        )
    )

    endpoints = [
        ("Standard Log Stream (with resume cursor)", "/stream/logs"),
        ("Firehose 5,000 events (ring-buffer stress)", "/stream/firehose"),
        ("Malformed JSON + Heartbeats (quarantine test)", "/stream/malformed"),
        ("Drop every 3 events (backoff + resume test)", "/stream/disconnect"),
    ]

    return html.Div(
        style={"fontFamily": "sans-serif", "padding": 16, "maxWidth": 1200, "margin": "0 auto"},
        children=[
            html.H2("dash-streams — Transport, Backpressure & Fault-Injection Bench"),
            html.Div(["Status: ", status_badge], style={"marginBottom": 12}),
            html.Div(
                style={"display": "flex", "gap": 12, "flexWrap": "wrap", "marginBottom": 12},
                children=[
                    dcc.Dropdown(
                        id="st-endpoint",
                        value="/stream/logs",
                        clearable=False,
                        style={"minWidth": 340},
                        options=[{"label": label, "value": url} for label, url in endpoints],
                    ),
                    dcc.Dropdown(
                        id="st-policy",
                        value="drop-oldest",
                        clearable=False,
                        style={"minWidth": 200},
                        options=[
                            {"label": f"Policy: {p}", "value": p}
                            for p in ["drop-oldest", "sample", "pause-upstream"]
                        ],
                    ),
                ],
            ),
            (
                LogStream(
                    id="st-stream",
                    url="/stream/logs",
                    format="ndjson",
                    overflow_policy="drop-oldest",
                    max_items=5000,
                    max_bytes=10 * 1024 * 1024,
                    height="320px",
                )
                if HAS_STREAMS
                else html.Div("LogStream unavailable", id="st-stream")
            ),
            html.Pre(
                id="st-inspector",
                style={
                    "background": "#0f172a",
                    "color": "#c4b5fd",
                    "padding": 12,
                    "borderRadius": 6,
                    "fontSize": 12,
                },
            ),
            html.P(
                "Tip: Test any endpoint directly with curl -N http://127.0.0.1:8054/stream/malformed",
                style={"color": "#475569", "fontSize": 13, "marginTop": 8},
            ),
        ],
    )


def register_callbacks(app: Dash) -> None:
    @app.callback(
        Output("st-stream", "url"),
        Output("st-stream", "overflow_policy"),
        Output("st-inspector", "children"),
        Input("st-endpoint", "value"),
        Input("st-policy", "value"),
    )
    def update_info(endpoint: str, policy: str):
        inspector = json.dumps(
            {
                "endpoint": endpoint,
                "overflowPolicy": policy,
                "dash_streams_installed": HAS_STREAMS,
                "curl_check": f"curl -N http://127.0.0.1:8054{endpoint}",
            },
            indent=2,
        )
        return endpoint if HAS_STREAMS else None, policy if HAS_STREAMS else None, inspector


def create_app() -> Dash:
    app = Dash(__name__, suppress_callback_exceptions=True)
    register_routes(app.server)
    app.layout = build_layout()
    register_callbacks(app)
    return app


if __name__ == "__main__":
    create_app().run(debug=True, port=8054)

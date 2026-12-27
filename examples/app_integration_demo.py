"""Dash demo covering telemetry, file streams, downloads, and dash-downloader."""

from __future__ import annotations

import json
import os
import secrets
import time
from pathlib import Path

from dash import Dash, Input, Output, callback, callback_context, html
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


@server.route("/telemetry/metrics.ndjson")
def telemetry_metrics_ndjson() -> Response:
    def generate():
        for index in range(300):
            yield (
                '{"name":"app.request.duration","value":'
                f"{12.5 + (index % 20)}"
                ',"unit":"ms","kind":"metric"}\n'
            )
            time.sleep(0.05)

    return Response(generate(), mimetype="application/x-ndjson")


@server.route("/telemetry/traces.ndjson")
def telemetry_traces_ndjson() -> Response:
    def generate():
        for index in range(120):
            status = "ERROR" if index % 11 == 0 else "OK"
            span = otel_emitter.create_span(
                "GET /telemetry",
                5 + (index % 37),
                status,
            )
            yield json.dumps(span, separators=(",", ":")) + "\n"
            time.sleep(0.05)

    return Response(generate(), mimetype="application/x-ndjson")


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


def nav_item(label: str, icon: str, active: bool = False) -> html.Div:
    return html.Div(
        [
            html.Span(icon, style={"width": 20, "textAlign": "center", "opacity": 0.9}),
            html.Span(label),
        ],
        style={
            "display": "flex",
            "alignItems": "center",
            "gap": 12,
            "height": 44,
            "padding": "0 14px",
            "borderRadius": 10,
            "fontSize": 13,
            "fontWeight": 600,
            "color": "#e8edf7" if active else "#9aa7bd",
            "background": "linear-gradient(90deg, rgba(99,102,241,.28), rgba(99,102,241,.08))"
            if active
            else "transparent",
            "borderLeft": "3px solid #818cf8" if active else "3px solid transparent",
        },
    )


def kpi_card(label: str, value: str, trend: str, accent: str) -> html.Div:
    return html.Div(
        [
            html.Div(
                [
                    html.Span(
                        trend,
                        style={
                            "fontSize": 11,
                            "fontWeight": 700,
                            "color": accent,
                            "background": f"{accent}14",
                            "border": f"1px solid {accent}30",
                            "borderRadius": 999,
                            "padding": "4px 8px",
                        },
                    ),
                ],
                style={"display": "flex", "justifyContent": "flex-end"},
            ),
            html.Div(label, style={"fontSize": 12, "fontWeight": 700, "color": "#8a94a6"}),
            html.Div(
                value, style={"fontSize": 26, "fontWeight": 800, "color": "#172033", "marginTop": 6}
            ),
        ],
        style={
            "background": "#ffffff",
            "border": "1px solid #e8edf5",
            "borderRadius": 16,
            "padding": "16px 18px",
            "boxShadow": "0 12px 34px rgba(30,41,59,.055)",
            "minHeight": 112,
        },
    )


bar_chart = html.Div(
    [
        html.Div(
            [
                html.Div(
                    "Monthly activity",
                    style={"fontSize": 13, "fontWeight": 800, "color": "#dbeafe"},
                ),
                html.Div(
                    [
                        html.Button(
                            "Today",
                            style={
                                "border": "none",
                                "background": "#f8fafc",
                                "color": "#475569",
                                "borderRadius": 7,
                                "fontSize": 11,
                                "fontWeight": 700,
                                "padding": "6px 10px",
                            },
                        ),
                        html.Button(
                            "Week",
                            style={
                                "border": "none",
                                "background": "transparent",
                                "color": "#94a3b8",
                                "borderRadius": 7,
                                "fontSize": 11,
                                "fontWeight": 700,
                                "padding": "6px 10px",
                            },
                        ),
                        html.Button(
                            "Month",
                            style={
                                "border": "none",
                                "background": "#5965f2",
                                "color": "#ffffff",
                                "borderRadius": 7,
                                "fontSize": 11,
                                "fontWeight": 700,
                                "padding": "6px 10px",
                            },
                        ),
                        html.Button(
                            "Year",
                            style={
                                "border": "none",
                                "background": "transparent",
                                "color": "#94a3b8",
                                "borderRadius": 7,
                                "fontSize": 11,
                                "fontWeight": 700,
                                "padding": "6px 10px",
                            },
                        ),
                    ],
                    style={"display": "flex", "gap": 2},
                ),
            ],
            style={"display": "flex", "justifyContent": "space-between", "alignItems": "center"},
        ),
        html.Div(
            [
                html.Div(
                    [
                        html.Div(
                            str(value),
                            style={
                                "position": "absolute",
                                "left": 0,
                                "top": -index,
                                "fontSize": 9,
                                "color": "#64748b",
                            },
                        )
                    ],
                    style={"display": "none"},
                )
                for index, value in enumerate([500, 400, 300, 200, 100, 0])
            ],
            style={"height": 0},
        ),
        html.Div(
            [
                html.Div(
                    [
                        html.Div(
                            style={
                                "height": f"{height * 0.42}px",
                                "width": "100%",
                                "background": "#5965f2",
                                "borderRadius": "4px 4px 0 0",
                                "boxShadow": "0 0 16px rgba(89,101,242,.24)",
                            }
                        ),
                        html.Div(
                            style={
                                "height": f"{height * 0.32}px",
                                "width": "100%",
                                "background": "#818cf8",
                                "borderRadius": "4px 4px 0 0",
                            }
                        ),
                        html.Div(
                            style={
                                "height": f"{height * 0.26}px",
                                "width": "100%",
                                "background": "#22d3ee",
                                "borderRadius": "4px 4px 0 0",
                            }
                        ),
                        html.Div(
                            month,
                            style={
                                "position": "absolute",
                                "bottom": -24,
                                "left": "50%",
                                "transform": "translateX(-50%)",
                                "fontSize": 9,
                                "color": "#64748b",
                            },
                        ),
                    ],
                    style={
                        "height": 180,
                        "width": "calc(100% / 12)",
                        "position": "relative",
                        "display": "flex",
                        "flexDirection": "column",
                        "justifyContent": "flex-end",
                        "padding": "0 5px",
                    },
                )
                for month, height in zip(
                    [
                        "Jan",
                        "Feb",
                        "Mar",
                        "Apr",
                        "May",
                        "Jun",
                        "Jul",
                        "Aug",
                        "Sep",
                        "Oct",
                        "Nov",
                        "Dec",
                    ],
                    [70, 62, 96, 74, 118, 86, 64, 108, 78, 54, 92, 118],
                )
            ],
            style={
                "height": 220,
                "display": "flex",
                "alignItems": "flex-end",
                "borderBottom": "1px solid #e2e8f0",
                "padding": "10px 8px 24px",
                "background": "repeating-linear-gradient(to bottom, rgba(148,163,184,.10) 0, "
                "rgba(148,163,184,.10) 1px, transparent 1px, transparent 44px)",
            },
        ),
    ],
    style={"width": "100%", "minHeight": 280},
)
app.layout = html.Div(
    [
        html.Aside(
            [
                html.Div(
                    [
                        html.Div(
                            "DS",
                            style={
                                "width": 38,
                                "height": 38,
                                "borderRadius": 12,
                                "display": "grid",
                                "placeItems": "center",
                                "background": "linear-gradient(135deg, #818cf8, #4f46e5)",
                                "color": "#ffffff",
                                "fontSize": 12,
                                "fontWeight": 900,
                                "boxShadow": "0 8px 24px rgba(99,102,241,.38)",
                            },
                        ),
                        html.Div(
                            [
                                html.Div(
                                    "dash-streams",
                                    style={
                                        "fontWeight": 800,
                                        "fontSize": 14,
                                        "letterSpacing": "-.2px",
                                    },
                                ),
                                html.Div(
                                    "ADMIN CONSOLE",
                                    style={"fontSize": 9, "letterSpacing": 1.4, "color": "#77849a"},
                                ),
                            ],
                        ),
                    ],
                    style={
                        "display": "flex",
                        "alignItems": "center",
                        "gap": 11,
                        "padding": "22px 20px",
                    },
                ),
                html.Div(
                    [
                        html.Div(
                            "WORKSPACE",
                            style={
                                "padding": "8px 18px",
                                "fontSize": 9,
                                "letterSpacing": 1.5,
                                "color": "#65748d",
                            },
                        ),
                        nav_item("Overview", "◈", True),
                        nav_item("Telemetry", "⌁"),
                        nav_item("File streams", "≋"),
                        nav_item("Downloads", "↓"),
                        nav_item("Integrations", "◇"),
                        html.Div(
                            "SYSTEM",
                            style={
                                "padding": "22px 18px 8px",
                                "fontSize": 9,
                                "letterSpacing": 1.5,
                                "color": "#65748d",
                            },
                        ),
                        nav_item("Diagnostics", "◎"),
                        nav_item("Settings", "⚙"),
                    ]
                ),
                html.Div(
                    [
                        html.Div(
                            [
                                html.Span("●", style={"color": "#22c55e", "fontSize": 10}),
                                html.Span(
                                    "All systems operational",
                                    style={"fontSize": 11, "color": "#bcc7d8"},
                                ),
                            ],
                            style={"display": "flex", "alignItems": "center", "gap": 8},
                        )
                    ],
                    style={
                        "marginTop": "auto",
                        "padding": "16px 20px",
                        "borderTop": "1px solid rgba(148,163,184,.10)",
                    },
                ),
            ],
            style={
                "width": 224,
                "minWidth": 224,
                "height": "100vh",
                "position": "sticky",
                "top": 0,
                "display": "flex",
                "flexDirection": "column",
                "background": "#0c1322",
                "color": "#ffffff",
            },
        ),
        html.Main(
            [
                html.Header(
                    [
                        html.Div(
                            [
                                html.Div(
                                    "Overview",
                                    style={
                                        "fontSize": 18,
                                        "fontWeight": 800,
                                        "color": "#172033",
                                        "letterSpacing": "-.3px",
                                    },
                                ),
                                html.Div(
                                    "Monday, 26 December",
                                    style={"fontSize": 11, "color": "#97a1b2", "marginTop": 3},
                                ),
                            ]
                        ),
                        html.Div(
                            [
                                html.Div(
                                    "● Live",
                                    style={
                                        "fontSize": 11,
                                        "fontWeight": 800,
                                        "color": "#15803d",
                                        "background": "#ecfdf5",
                                        "border": "1px solid #bbf7d0",
                                        "borderRadius": 999,
                                        "padding": "7px 10px",
                                    },
                                ),
                                html.Div(
                                    "RS",
                                    style={
                                        "width": 34,
                                        "height": 34,
                                        "borderRadius": "50%",
                                        "display": "grid",
                                        "placeItems": "center",
                                        "background": "#172033",
                                        "color": "#ffffff",
                                        "fontSize": 11,
                                        "fontWeight": 800,
                                    },
                                ),
                            ],
                            style={"display": "flex", "alignItems": "center", "gap": 10},
                        ),
                    ],
                    style={
                        "height": 72,
                        "display": "flex",
                        "alignItems": "center",
                        "justifyContent": "space-between",
                        "padding": "0 28px",
                        "background": "#ffffff",
                        "borderBottom": "1px solid #e9edf4",
                    },
                ),
                html.Div(
                    [
                        html.Div(
                            [
                                html.Div(
                                    [
                                        html.Div(
                                            [
                                                html.Div(
                                                    "Performance overview",
                                                    style={
                                                        "fontSize": 18,
                                                        "fontWeight": 800,
                                                        "color": "#172033",
                                                    },
                                                ),
                                                html.Div(
                                                    "Streaming telemetry and transfer activity",
                                                    style={
                                                        "fontSize": 12,
                                                        "color": "#929daf",
                                                        "marginTop": 4,
                                                    },
                                                ),
                                            ]
                                        ),
                                        html.Div(
                                            [
                                                html.Button(
                                                    "Download report",
                                                    id="download-report",
                                                    style={
                                                        "border": "1px solid #dde3ec",
                                                        "background": "#ffffff",
                                                        "color": "#344054",
                                                        "borderRadius": 9,
                                                        "padding": "9px 12px",
                                                        "fontWeight": 700,
                                                        "cursor": "pointer",
                                                    },
                                                ),
                                                html.Button(
                                                    "Export",
                                                    id="download-generator",
                                                    style={
                                                        "border": "none",
                                                        "background": "#5965f2",
                                                        "color": "#ffffff",
                                                        "borderRadius": 9,
                                                        "padding": "9px 12px",
                                                        "fontWeight": 700,
                                                        "cursor": "pointer",
                                                        "boxShadow": (
                                                            "0 8px 20px rgba(89,101,242,.24)"
                                                        ),
                                                    },
                                                ),
                                                html.Button(
                                                    "Native file",
                                                    id="download-native",
                                                    style={
                                                        "border": "1px solid #dde3ec",
                                                        "background": "#ffffff",
                                                        "color": "#344054",
                                                        "borderRadius": 9,
                                                        "padding": "9px 12px",
                                                        "fontWeight": 700,
                                                        "cursor": "pointer",
                                                    },
                                                ),
                                            ],
                                            style={"display": "flex", "gap": 8, "flexWrap": "wrap"},
                                        ),
                                    ],
                                    style={
                                        "display": "flex",
                                        "alignItems": "center",
                                        "justifyContent": "space-between",
                                        "gap": 16,
                                        "marginBottom": 18,
                                    },
                                ),
                                html.Div(
                                    [
                                        kpi_card("Metric samples", "300", "+18.6%", "#6366f1"),
                                        kpi_card("Trace spans", "120", "+12.4%", "#0ea5e9"),
                                        kpi_card("File payload", "512 KB", "Range", "#10b981"),
                                        kpi_card("Active streams", "3", "Live", "#f59e0b"),
                                    ],
                                    style={
                                        "display": "grid",
                                        "gridTemplateColumns": (
                                            "repeat(auto-fit, minmax(150px, 1fr))"
                                        ),
                                        "gap": 12,
                                        "marginBottom": 16,
                                    },
                                ),
                                html.Div(
                                    [
                                        html.Section(
                                            [
                                                html.Div(
                                                    [
                                                        html.Div(
                                                            "Request duration",
                                                            style={
                                                                "fontSize": 13,
                                                                "fontWeight": 800,
                                                                "color": "#dbeafe",
                                                            },
                                                        ),
                                                        html.Div(
                                                            "Live OpenTelemetry metric stream",
                                                            style={
                                                                "fontSize": 11,
                                                                "color": "#9bb0d1",
                                                                "marginTop": 3,
                                                            },
                                                        ),
                                                    ]
                                                ),
                                                StreamSparkline(
                                                    id="telemetry-sparkline",
                                                    url="/telemetry/metrics.ndjson",
                                                    max_points=200,
                                                    width=640,
                                                    height=220,
                                                    style={
                                                        "width": "100%",
                                                        "maxWidth": "100%",
                                                        "display": "block",
                                                        "borderRadius": 8,
                                                    },
                                                    theme={
                                                        "accent": "#7dd3fc",
                                                        "background": "#11264d",
                                                    },
                                                ),
                                            ],
                                            style={
                                                "background": "#11264d",
                                                "border": "1px solid #1d3869",
                                                "borderRadius": 16,
                                                "padding": "18px",
                                                "boxShadow": "0 12px 34px rgba(15,35,75,.18)",
                                                "minWidth": 320,
                                            },
                                        ),
                                        html.Section(
                                            [
                                                html.Div(
                                                    [
                                                        html.Div(
                                                            "Distributed traces",
                                                            style={
                                                                "fontSize": 13,
                                                                "fontWeight": 800,
                                                                "color": "#172033",
                                                            },
                                                        ),
                                                        html.Div(
                                                            "Live span activity",
                                                            style={
                                                                "fontSize": 11,
                                                                "color": "#98a2b3",
                                                                "marginTop": 3,
                                                            },
                                                        ),
                                                    ],
                                                    style={"marginBottom": 10},
                                                ),
                                                StreamTable(
                                                    id="trace-table",
                                                    url="/telemetry/traces.ndjson",
                                                    format="ndjson",
                                                    max_items=120,
                                                    close_on_done=True,
                                                    height="260px",
                                                    style={
                                                        "background": "#ffffff",
                                                        "border": "1px solid #edf0f5",
                                                    },
                                                    theme={
                                                        "foreground": "#344054",
                                                        "border": "#edf0f5",
                                                    },
                                                ),
                                            ],
                                            style={
                                                "background": "#ffffff",
                                                "border": "1px solid #e8edf5",
                                                "borderRadius": 16,
                                                "padding": "18px",
                                                "boxShadow": "0 12px 34px rgba(30,41,59,.055)",
                                                "minWidth": 320,
                                            },
                                        ),
                                    ],
                                    style={
                                        "display": "grid",
                                        "gridTemplateColumns": (
                                            "repeat(auto-fit, minmax(320px, 1fr))"
                                        ),
                                        "gap": 12,
                                    },
                                ),
                                html.Section(
                                    [
                                        html.Div(
                                            [
                                                html.Div(
                                                    "File stream",
                                                    style={
                                                        "fontSize": 13,
                                                        "fontWeight": 800,
                                                        "color": "#172033",
                                                    },
                                                ),
                                                html.Div(
                                                    "Range-aware binary transfer",
                                                    style={
                                                        "fontSize": 11,
                                                        "color": "#98a2b3",
                                                        "marginTop": 3,
                                                    },
                                                ),
                                            ],
                                            style={"marginBottom": 10},
                                        ),
                                        LogStream(
                                            id="file-log",
                                            url="/stream/file",
                                            format="raw",
                                            max_items=100,
                                            max_bytes=1024 * 1024,
                                            close_on_done=True,
                                            height="180px",
                                            theme={
                                                "background": "#fbfcfe",
                                                "foreground": "#344054",
                                                "border": "#edf0f5",
                                            },
                                        ),
                                    ],
                                    style={
                                        "marginTop": 12,
                                        "background": "#ffffff",
                                        "border": "1px solid #e8edf5",
                                        "borderRadius": 16,
                                        "padding": "18px",
                                        "boxShadow": "0 12px 34px rgba(30,41,59,.055)",
                                    },
                                ),
                                Downloader(id="downloader"),
                            ],
                            style={
                                "minHeight": "calc(100vh - 72px)",
                                "background": "#f4f7fb",
                                "padding": "24px 28px",
                            },
                        )
                    ]
                ),
            ],
            style={"minWidth": 0, "flex": 1, "background": "#f4f7fb"},
        ),
    ],
    style={
        "display": "flex",
        "minHeight": "100vh",
        "background": "#f4f7fb",
        "fontFamily": "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSegoeUI, sans-serif",
        "color": "#172033",
    },
)


@callback(
    Output("downloader", "download"),
    Input("download-report", "n_clicks"),
    Input("download-generator", "n_clicks"),
    Input("download-native", "n_clicks"),
    prevent_initial_call=True,
)
def prepare_download(
    report_clicks: int | None,
    generator_clicks: int | None,
    native_clicks: int | None,
) -> dict[str, object]:
    triggered = callback_context.triggered_id
    if triggered == "download-generator":

        def chunks():
            for index in range(100):
                yield f"{index},{secrets.token_hex(8)}\n".encode()

        return downloads.stream_generator(chunks, filename="generated.csv")
    if triggered == "download-native":
        descriptor = downloads.stream_file("large.bin", filename="large.bin")
        descriptor["mode"] = "native"
        return descriptor
    return downloads.stream_file("report.csv", filename="report.csv")


if __name__ == "__main__":
    app.run(debug=True)

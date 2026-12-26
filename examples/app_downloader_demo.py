"""Standalone test app for dash-downloader: streaming large files, MIME types & error recovery."""

from __future__ import annotations

import json

from dash import Dash, Input, Output, dcc, html
from flask import Response, abort, stream_with_context

try:
    import dash_downloader as dd

    HAS_DOWNLOADER = True
except ImportError:
    dd = None
    HAS_DOWNLOADER = False


def register_routes(server) -> None:
    @server.route("/download/small")
    def download_small() -> Response:
        return Response(
            "col1,col2\n1,alpha\n2,beta\n",
            mimetype="text/csv",
            headers={"Content-Disposition": 'attachment; filename="small_sample.csv"'},
        )

    @server.route("/download/large")
    def download_large() -> Response:
        # Streams 25 MB in 64 KB chunks to verify memory stays flat.
        chunk = b"0123456789abcdef" * 4096  # 64 KB
        total_chunks = 400

        def generate():
            for _ in range(total_chunks):
                yield chunk

        return Response(
            stream_with_context(generate()),
            mimetype="application/octet-stream",
            headers={
                "Content-Disposition": 'attachment; filename="stream_25mb.bin"',
                "Content-Length": str(len(chunk) * total_chunks),
            },
        )

    @server.route("/download/unicode-name")
    def download_unicode() -> Response:
        return Response(
            "Unicode content: पुणे 🚀\n",
            mimetype="text/plain; charset=utf-8",
            headers={
                "Content-Disposition": (
                    "attachment; filename*=UTF-8''report-%E0%A4%AA%E0%A5%81%E0%A4%A3%E0%A5%87.txt"
                )
            },
        )

    @server.route("/download/error-500")
    def download_error() -> Response:
        abort(500, description="Intentional 500 error for downloader recovery test")

    @server.route("/download/empty")
    def download_empty() -> Response:
        return Response(
            b"",
            mimetype="application/octet-stream",
            headers={"Content-Disposition": 'attachment; filename="empty_0bytes.bin"'},
        )


def build_layout() -> html.Div:
    status_badge = (
        html.Span("dash-downloader loaded", style={"color": "#16a34a", "fontWeight": 600})
        if HAS_DOWNLOADER
        else html.Span(
            "dash-downloader not installed (Flask streaming endpoints are still live)",
            style={"color": "#d97706", "fontWeight": 600},
        )
    )

    endpoints = [
        ("Small CSV (baseline)", "/download/small"),
        ("Large 25 MB Stream (flat memory)", "/download/large"),
        ("Unicode Filename (UTF-8)", "/download/unicode-name"),
        ("Empty 0-byte File", "/download/empty"),
        ("HTTP 500 Error Handling", "/download/error-500"),
    ]

    return html.Div(
        style={"fontFamily": "sans-serif", "padding": 16, "maxWidth": 1200, "margin": "0 auto"},
        children=[
            html.H2("dash-downloader — Streaming Download & Edge-Case Test Bench"),
            html.Div(["Status: ", status_badge], style={"marginBottom": 12}),
            html.Table(
                style={"width": "100%", "borderCollapse": "collapse", "marginBottom": 16},
                children=[
                    html.Thead(
                        html.Tr(
                            [
                                html.Th(
                                    "Scenario",
                                    style={
                                        "textAlign": "left",
                                        "padding": 8,
                                        "borderBottom": "1px solid #cbd5e1",
                                    },
                                ),
                                html.Th(
                                    "Endpoint",
                                    style={
                                        "textAlign": "left",
                                        "padding": 8,
                                        "borderBottom": "1px solid #cbd5e1",
                                    },
                                ),
                                html.Th(
                                    "Direct Browser Test",
                                    style={
                                        "textAlign": "left",
                                        "padding": 8,
                                        "borderBottom": "1px solid #cbd5e1",
                                    },
                                ),
                            ]
                        )
                    ),
                    html.Tbody(
                        [
                            html.Tr(
                                [
                                    html.Td(
                                        label,
                                        style={"padding": 8, "borderBottom": "1px solid #e2e8f0"},
                                    ),
                                    html.Td(
                                        html.Code(url),
                                        style={"padding": 8, "borderBottom": "1px solid #e2e8f0"},
                                    ),
                                    html.Td(
                                        html.A("Trigger", href=url, target="_blank"),
                                        style={"padding": 8, "borderBottom": "1px solid #e2e8f0"},
                                    ),
                                ]
                            )
                            for label, url in endpoints
                        ]
                    ),
                ],
            ),
            html.Div(
                style={"display": "flex", "gap": 12, "alignItems": "center"},
                children=[
                    dcc.Dropdown(
                        id="dl-target",
                        value="/download/large",
                        clearable=False,
                        style={"minWidth": 300},
                        options=[{"label": label, "value": url} for label, url in endpoints],
                    ),
                    html.Button("Inspect Endpoint Config", id="dl-btn", n_clicks=0),
                ],
            ),
            (
                dd.Downloader(id="dl-downloader", mode="stream", progress_throttle_ms=100)
                if HAS_DOWNLOADER
                else html.Div("dash-downloader unavailable", id="dl-downloader")
            ),
            html.Pre(
                id="dl-inspector",
                style={
                    "background": "#0f172a",
                    "color": "#bbf7d0",
                    "padding": 12,
                    "borderRadius": 6,
                    "marginTop": 12,
                    "fontSize": 12,
                },
            ),
        ],
    )


def register_callbacks(app: Dash) -> None:
    @app.callback(
        Output("dl-downloader", "download"),
        Output("dl-inspector", "children"),
        Input("dl-target", "value"),
        Input("dl-btn", "n_clicks"),
    )
    def inspect_target(url: str, clicks: int):
        inspector = json.dumps(
            {"selected_url": url, "clicks": clicks, "installed": HAS_DOWNLOADER}, indent=2
        )
        descriptor = None
        if HAS_DOWNLOADER and url not in {"/download/error-500"}:
            filename = url.rsplit("/", 1)[-1]
            descriptor = dd.signed_url_download(url, filename=filename, size_bytes=None)
        return descriptor, inspector


def create_app() -> Dash:
    app = Dash(__name__, suppress_callback_exceptions=True)
    register_routes(app.server)
    app.layout = build_layout()
    register_callbacks(app)
    return app


if __name__ == "__main__":
    create_app().run(debug=True, port=8053)

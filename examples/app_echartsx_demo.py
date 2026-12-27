"""Standalone test app for dash-echartsx: themes, PNG/SVG export, binary NumPy & edge cases."""

from __future__ import annotations

import json

import numpy as np
from dash import Dash, Input, Output, callback_context, dcc, html

try:
    import dash_echartsx as dex

    HAS_ECHARTSX = True
except ImportError:
    dex = None
    HAS_ECHARTSX = False


def build_option(mode: str, theme: str) -> dict:
    if mode == "empty":
        return {
            "title": {"text": "Empty Series Edge Case"},
            "xAxis": {"type": "category", "data": []},
            "yAxis": {},
            "series": [],
        }
    if mode == "nan_inf":
        return {
            "title": {"text": "NaN / None / Extreme Values"},
            "xAxis": {"type": "category", "data": ["A", "B", "C", "D", "E"]},
            "yAxis": {"type": "value"},
            "series": [{"type": "line", "data": [10, None, 1e9, -1e9, 42]}],
        }
    if mode == "dense_numpy":
        arr = np.sin(np.linspace(0, 40 * np.pi, 10_000)).astype(np.float32)
        return {
            "title": {"text": f"Dense NumPy Series (10,000 pts, theme={theme})"},
            "xAxis": {"type": "category", "data": list(range(len(arr)))},
            "yAxis": {"type": "value"},
            "series": [{"type": "line", "showSymbol": False, "large": True, "data": arr.tolist()}],
            "toolbox": {"feature": {"saveAsImage": {"type": "png"}}},
        }
    return {
        "title": {"text": f"Standard Bar/Line Combo (theme={theme})"},
        "tooltip": {"trigger": "axis"},
        "toolbox": {"feature": {"saveAsImage": {"type": "svg"}}},
        "xAxis": {"type": "category", "data": ["Mon", "Tue", "Wed", "Thu", "Fri"]},
        "yAxis": {"type": "value"},
        "series": [
            {"name": "Throughput", "type": "bar", "data": [120, 200, 150, 80, 270]},
            {"name": "Latency", "type": "line", "data": [12, 18, 15, 9, 24]},
        ],
    }


def build_layout() -> html.Div:
    status_badge = (
        html.Span("dash-echartsx loaded", style={"color": "#16a34a", "fontWeight": 600})
        if HAS_ECHARTSX
        else html.Span(
            "dash-echartsx not installed (running option/edge-case generator only)",
            style={"color": "#d97706", "fontWeight": 600},
        )
    )

    return html.Div(
        style={"fontFamily": "sans-serif", "padding": 16, "maxWidth": 1200, "margin": "0 auto"},
        children=[
            html.H2("dash-echartsx — Themes, Export, Binary NumPy & Edge-Case Bench"),
            html.Div(["Status: ", status_badge], style={"marginBottom": 12}),
            html.Div(
                style={"display": "flex", "gap": 12, "flexWrap": "wrap", "marginBottom": 12},
                children=[
                    dcc.Dropdown(
                        id="ec-mode",
                        value="standard",
                        clearable=False,
                        style={"minWidth": 260},
                        options=[
                            {"label": "Standard Bar/Line Combo (SVG Export)", "value": "standard"},
                            {"label": "Dense NumPy 10k pts (PNG Export)", "value": "dense_numpy"},
                            {"label": "Empty Series Edge Case", "value": "empty"},
                            {"label": "NaN / None / Extreme Values", "value": "nan_inf"},
                        ],
                    ),
                    dcc.Dropdown(
                        id="ec-theme",
                        value="dark",
                        clearable=False,
                        style={"minWidth": 160},
                        options=[
                            {"label": f"Theme: {t}", "value": t}
                            for t in ["light", "dark", "vintage", "macarons"]
                        ],
                    ),
                    html.Button("Trigger PNG Export", id="ec-export-png", n_clicks=0),
                    html.Button("Trigger SVG Export", id="ec-export-svg", n_clicks=0),
                ],
            ),
            html.Div(
                id="ec-chart-slot",
                children=(
                    dex.DashEChartsX(
                        id="ec-chart",
                        option={},
                        theme="dark",
                        renderer="canvas",
                        style={"height": "420px", "width": "100%"},
                    )
                    if HAS_ECHARTSX
                    else html.Pre(
                        "Option payload preview appears below.",
                        style={
                            "background": "#1e293b",
                            "color": "#e2e8f0",
                            "padding": 12,
                            "borderRadius": 6,
                        },
                    )
                ),
            ),
            html.Pre(
                id="ec-inspector",
                style={
                    "background": "#0f172a",
                    "color": "#fde68a",
                    "padding": 12,
                    "borderRadius": 6,
                    "maxHeight": 300,
                    "overflowY": "auto",
                    "fontSize": 12,
                    "marginTop": 12,
                },
            ),
        ],
    )


def register_callbacks(app: Dash) -> None:
    @app.callback(
        Output("ec-chart", "option"),
        Output("ec-chart", "theme"),
        Output("ec-chart", "download_chart"),
        Output("ec-inspector", "children"),
        Input("ec-mode", "value"),
        Input("ec-theme", "value"),
        Input("ec-export-png", "n_clicks"),
        Input("ec-export-svg", "n_clicks"),
    )
    def update_chart(mode: str, theme: str, png_clicks: int, svg_clicks: int):
        option = build_option(mode, theme)
        preview = {
            "mode": mode,
            "theme": theme,
            "series_count": len(option.get("series", [])),
            "first_series_len": len(option["series"][0]["data"]) if option.get("series") else 0,
            "export_requests": {"png": png_clicks, "svg": svg_clicks},
            "title": option.get("title"),
        }
        download_request = None
        triggered = callback_context.triggered
        if triggered and "ec-export-png" in triggered[0]["prop_id"]:
            download_request = {"type": "png", "pixelRatio": 2}
        if triggered and "ec-export-svg" in triggered[0]["prop_id"]:
            download_request = {"type": "svg"}
        return option, theme, download_request, json.dumps(preview, indent=2)


def create_app() -> Dash:
    app = Dash(__name__, suppress_callback_exceptions=True)
    app.layout = build_layout()
    register_callbacks(app)
    return app


if __name__ == "__main__":
    create_app().run(debug=True, port=8052)

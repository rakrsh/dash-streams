"""Unified UI/UX-polished Open-Meteo Weather Observatory & Component Test Bench."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
from dash import Dash, Input, Output, clientside_callback, dcc, html

from dash_streams import LogStream

EXAMPLES_DIR = Path(__file__).resolve().parent
if str(EXAMPLES_DIR) not in sys.path:
    sys.path.insert(0, str(EXAMPLES_DIR))

try:
    from services.routes import HAS_STREAMS, register_routes
    from services.weather_client import STATIONS, fetch_weather, stations_geojson
except ImportError:
    from .services.routes import HAS_STREAMS, register_routes
    from .services.weather_client import STATIONS, fetch_weather, stations_geojson

try:
    import dash_openlayers as dol  # noqa: F401

    HAS_OL = True
except ImportError:
    HAS_OL = False

try:
    import dash_echartsx as dex  # noqa: F401

    HAS_EC = True
except ImportError:
    HAS_EC = False

try:
    import dash_downloader as dd  # noqa: F401

    HAS_DL = True
except ImportError:
    HAS_DL = False

map_component = (
    dol.Map(
        id="weather-map",
        center=[79.0, 20.5],
        zoom=4,
        style={"height": "340px", "width": "100%"},
        children=[
            dol.TileLayer(id="weather-map-osm", source="OSM"),
            dol.VectorLayer(
                id="weather-vector",
                data=stations_geojson("stations", "pune"),
                clusterDistance=18,
            ),
            dol.SelectInteraction(id="weather-map-select", layerId="weather-vector"),
        ],
    )
    if HAS_OL
    else dcc.Graph(
        id="weather-map",
        config={"displayModeBar": False},
        style={"height": "340px"},
    )
)

chart_component = (
    dex.DashEChartsX(
        id="weather-chart",
        option={},
        theme="dark",
        renderer="canvas",
        style={"height": "340px", "width": "100%"},
    )
    if HAS_EC
    else dcc.Graph(
        id="weather-chart",
        config={"displayModeBar": False},
        style={"height": "340px"},
    )
)

app = Dash(__name__, suppress_callback_exceptions=True)
app.title = "Weather Telemetry Observatory — Dash Component Suite"
register_routes(app.server)


@app.server.route("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "dash-streams-weather",
    }


def _component_pills() -> list[html.Span]:
    items = [
        ("dash-openlayers", HAS_OL),
        ("dash-echartsx", HAS_EC),
        ("dash-downloader", HAS_DL),
        ("dash-streams", HAS_STREAMS),
    ]
    return [
        html.Span(
            f"{'●' if ok else '○'} {name}",
            className=f"pill {'pill-live' if ok else 'pill-warn'}",
        )
        for name, ok in items
    ]


def _build_chart_figure(station_key: str, days: int, series_mode: str) -> dict:
    payload = fetch_weather(station_key, forecast_days=days)
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])
    temps = hourly.get("temperature_2m", [])
    humidity = hourly.get("relative_humidity_2m", [])
    wind = hourly.get("wind_speed_10m", [])

    if series_mode == "empty":
        traces = []
    elif series_mode == "numpy_10k":
        arr = (np.sin(np.linspace(0, 32 * np.pi, 10_000)).astype(np.float32) * 8 + 25).tolist()
        traces = [
            {
                "x": list(range(len(arr))),
                "y": arr,
                "type": "scatter",
                "mode": "lines",
                "name": "NumPy 10k Telemetry",
                "line": {"color": "#38bdf8", "width": 1.5},
            }
        ]
    elif series_mode == "nan_extreme":
        traces = [
            {
                "x": ["T-4", "T-3", "T-2", "T-1", "T-0"],
                "y": [24.5, None, 1e6, -1e6, 27.1],
                "type": "scatter",
                "mode": "lines+markers",
                "name": "NaN / Extreme Edge",
                "line": {"color": "#fb7185"},
            }
        ]
    else:
        traces = [
            {
                "x": times,
                "y": temps,
                "type": "scatter",
                "mode": "lines",
                "name": "Temp (°C)",
                "line": {"color": "#38bdf8", "width": 2.5},
            },
            {
                "x": times,
                "y": humidity,
                "type": "scatter",
                "mode": "lines",
                "name": "Humidity (%)",
                "yaxis": "y2",
                "line": {"color": "#34d399", "width": 1.8, "dash": "dot"},
            },
            {
                "x": times,
                "y": wind,
                "type": "bar",
                "name": "Wind (km/h)",
                "opacity": 0.35,
                "marker": {"color": "#fbbf24"},
            },
        ]

    return {
        "data": traces,
        "layout": {
            "paper_bgcolor": "rgba(0,0,0,0)",
            "plot_bgcolor": "rgba(5,9,18,0.65)",
            "font": {"color": "#e2e8f0", "size": 12},
            "margin": {"l": 48, "r": 48, "t": 24, "b": 40},
            "legend": {"orientation": "h", "y": 1.14},
            "xaxis": {"gridcolor": "rgba(148,163,184,0.12)"},
            "yaxis": {"gridcolor": "rgba(148,163,184,0.12)", "title": "°C / km/h"},
            "yaxis2": {
                "overlaying": "y",
                "side": "right",
                "showgrid": False,
                "title": "% RH",
            },
        },
    }


def _build_map_figure(geo_mode: str, active_station: str) -> dict:
    fc = stations_geojson(geo_mode, active_station)
    lats, lons, texts, colors = [], [], [], []
    for feat in fc.get("features", []):
        geom = feat.get("geometry")
        if not geom or geom.get("type") != "Point":
            continue
        lon, lat = geom["coordinates"]
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        props = feat.get("properties", {})
        lats.append(lat)
        lons.append(lon)
        texts.append(
            f"{props.get('name')} — {props.get('temp_c')}°C, {props.get('humidity_pct')}% RH"
        )
        colors.append("#38bdf8" if props.get("active") else "#34d399")

    return {
        "data": [
            {
                "type": "scattergeo",
                "lat": lats,
                "lon": lons,
                "text": texts,
                "mode": "markers+text",
                "textposition": "top center",
                "marker": {"size": 12, "color": colors, "line": {"color": "#0f172a", "width": 1.5}},
            }
        ],
        "layout": {
            "paper_bgcolor": "rgba(0,0,0,0)",
            "geo": {
                "scope": "asia",
                "center": {"lat": 20.5, "lon": 79.0},
                "projection": {"scale": 4.2},
                "bgcolor": "rgba(5,9,18,0.65)",
                "landcolor": "#162033",
                "countrycolor": "#334155",
                "showcountries": True,
            },
            "margin": {"l": 0, "r": 0, "t": 0, "b": 0},
        },
    }


app.layout = html.Div(
    id="weather-app",
    className="app-shell weather-theme-berry",
    children=[
        html.Header(
            className="topbar",
            children=[
                html.Div(
                    children=[
                        html.H1("Weather Telemetry Observatory", className="brand-title"),
                        html.P(
                            "Open-Meteo API integration & stress bench for dash-openlayers, "
                            "dash-echartsx, dash-downloader, and dash-streams",
                            className="brand-subtitle",
                        ),
                    ]
                ),
                html.Div(
                    style={"display": "flex", "gap": 8, "flexWrap": "wrap"},
                    children=_component_pills(),
                ),
                dcc.Dropdown(
                    id="weather-theme-select",
                    value="berry",
                    clearable=False,
                    style={"width": 150},
                    options=[
                        {"label": "Berry", "value": "berry"},
                        {"label": "Light", "value": "light"},
                        {"label": "Dark", "value": "dark"},
                        {"label": "Ocean", "value": "ocean"},
                    ],
                ),
            ],
        ),
        html.Div(
            className="controls-bar",
            children=[
                html.Div(
                    className="control-card",
                    children=[
                        html.Label("Station", className="control-label"),
                        dcc.Dropdown(
                            id="station-select",
                            value="pune",
                            clearable=False,
                            options=[
                                {"label": f"{s.name} ({s.region})", "value": k}
                                for k, s in STATIONS.items()
                            ],
                        ),
                    ],
                ),
                html.Div(
                    className="control-card",
                    children=[
                        html.Label("Forecast Window", className="control-label"),
                        dcc.Dropdown(
                            id="days-select",
                            value=2,
                            clearable=False,
                            options=[{"label": f"{d} Days", "value": d} for d in [1, 2, 5, 7]],
                        ),
                    ],
                ),
                html.Div(
                    className="control-card",
                    children=[
                        html.Label("GeoJSON Edge Case", className="control-label"),
                        dcc.Dropdown(
                            id="geo-mode-select",
                            value="stations",
                            clearable=False,
                            options=[
                                {"label": "All Stations (GeoJSON)", "value": "stations"},
                                {"label": "Empty FeatureCollection", "value": "empty_fc"},
                                {"label": "Out-of-Bounds Coords", "value": "invalid_coords"},
                                {"label": "Null Geometry", "value": "null_geometry"},
                            ],
                        ),
                    ],
                ),
                html.Div(
                    className="control-card",
                    children=[
                        html.Label("Chart Stress Mode", className="control-label"),
                        dcc.Dropdown(
                            id="chart-mode-select",
                            value="telemetry",
                            clearable=False,
                            options=[
                                {"label": "Multi-Series Weather", "value": "telemetry"},
                                {"label": "NumPy 10k Signal", "value": "numpy_10k"},
                                {"label": "NaN / Extreme Values", "value": "nan_extreme"},
                                {"label": "Empty Series", "value": "empty"},
                            ],
                        ),
                    ],
                ),
                html.Button("Refresh API", id="refresh-btn", className="btn-primary", n_clicks=0),
            ],
        ),
        html.Div(
            className="kpi-grid",
            children=[
                html.Div(
                    className="kpi-card",
                    children=[
                        html.Div("Temperature", className="kpi-title"),
                        html.Div(id="kpi-temp", className="kpi-value"),
                        html.Div(id="kpi-source", className="kpi-meta"),
                    ],
                ),
                html.Div(
                    className="kpi-card",
                    children=[
                        html.Div("Humidity", className="kpi-title"),
                        html.Div(id="kpi-rh", className="kpi-value"),
                        html.Div("Relative RH", className="kpi-meta"),
                    ],
                ),
                html.Div(
                    className="kpi-card",
                    children=[
                        html.Div("Wind Speed", className="kpi-title"),
                        html.Div(id="kpi-wind", className="kpi-value"),
                        html.Div("10m elevation", className="kpi-meta"),
                    ],
                ),
                html.Div(
                    className="kpi-card",
                    children=[
                        html.Div("Precipitation", className="kpi-title"),
                        html.Div(id="kpi-precip", className="kpi-value"),
                        html.Div("Hourly mm", className="kpi-meta"),
                    ],
                ),
            ],
        ),
        html.Section(
            className="panel stream-panel",
            children=[
                html.Div(
                    className="panel-header",
                    children=[
                        html.Div(
                            [
                                html.H2("Live Weather Telemetry", className="panel-title"),
                                html.Div(
                                    id="weather-stream-status",
                                    className="stream-status",
                                    children="connecting",
                                ),
                            ]
                        ),
                        dcc.Dropdown(
                            id="stream-mode-select",
                            value="normal",
                            clearable=False,
                            style={"width": 170},
                            options=[
                                {"label": "Normal SSE", "value": "normal"},
                                {"label": "Firehose", "value": "firehose"},
                                {"label": "Malformed", "value": "malformed"},
                                {"label": "Disconnect", "value": "disconnect"},
                            ],
                        ),
                    ],
                ),
                html.Div(
                    id="weather-stream-stats",
                    className="stream-kpi-strip",
                    children="Waiting for live frames...",
                ),
                LogStream(
                    id="weather-log-stream",
                    url="/stream/weather?station=pune&mode=normal",
                    format="ndjson",
                    max_items=500,
                    max_bytes=5 * 1024 * 1024,
                    height="230px",
                    close_on_done=True,
                    className="weather-log-stream",
                    theme={
                        "background": "#ffffff",
                        "foreground": "#1e293b",
                        "border": "#dbe4ef",
                        "accent": "#2563eb",
                    },
                ),
            ],
        ),
        html.Div(
            className="bento-grid",
            children=[
                html.Section(
                    className="panel",
                    children=[
                        html.Div(
                            className="panel-header",
                            children=[
                                html.H2(
                                    "Spatial Network (dash-openlayers)", className="panel-title"
                                ),
                                html.Span("GeoJSON + Edge Cases", className="pill"),
                            ],
                        ),
                        map_component,
                    ],
                ),
                html.Section(
                    className="panel",
                    children=[
                        html.Div(
                            className="panel-header",
                            children=[
                                html.H2(
                                    "Telemetry Series (dash-echartsx)", className="panel-title"
                                ),
                                html.Span("Export / Stress Ready", className="pill"),
                            ],
                        ),
                        chart_component,
                    ],
                ),
            ],
        ),
        html.Div(
            className="bento-grid",
            children=[
                html.Section(
                    className="panel",
                    children=[
                        html.Div(
                            className="panel-header",
                            children=[
                                html.H2(
                                    "Dataset Exports (dash-downloader)", className="panel-title"
                                ),
                                html.Span("Streaming + Edge Routes", className="pill"),
                            ],
                        ),
                        html.Div(id="download-links"),
                    ],
                ),
                html.Section(
                    className="panel",
                    children=[
                        html.Div(
                            className="panel-header",
                            children=[
                                html.H2(
                                    "Live SSE Telemetry Stream (dash-streams)",
                                    className="panel-title",
                                ),
                                html.Span("Live", className="pill pill-live"),
                            ],
                        ),
                    ],
                ),
            ],
        ),
        html.Section(
            className="panel",
            children=[
                html.Div(
                    className="panel-header",
                    children=[
                        html.H2("GeoJSON Feature Inspector", className="panel-title"),
                        html.Span("Sanitized Payload", className="pill"),
                    ],
                ),
                html.Pre(id="geojson-inspector", className="code-box"),
            ],
        ),
    ],
)


def _refresh_weather_values(station_key: str, days: int, geo_mode: str, chart_mode: str):
    payload = fetch_weather(station_key, forecast_days=days)
    cur = payload.get("current", {})
    temp_str = f"{cur.get('temperature_2m', '—')} °C"
    rh_str = f"{cur.get('relative_humidity_2m', '—')}%"
    wind_str = f"{cur.get('wind_speed_10m', '—')} km/h"
    precip_str = f"{cur.get('precipitation', 0.0)} mm"
    source_str = f"Source: {payload.get('source', 'open-meteo')}"

    map_fig = _build_map_figure(geo_mode, station_key)
    chart_fig = _build_chart_figure(station_key, days, chart_mode)

    rows = [
        ("CSV Forecast", f"/api/weather/export.csv?station={station_key}&days={days}"),
        ("NDJSON Telemetry", f"/api/weather/export.ndjson?station={station_key}"),
        ("25 MB Chunked Stream", "/api/weather/export-large.bin"),
        ("UTF-8 Filename Edge", "/api/weather/export-unicode.txt"),
        ("0-Byte Empty Edge", "/api/weather/export-empty.bin"),
        ("HTTP 500 Recovery Edge", "/api/weather/export-500"),
    ]
    table = html.Table(
        className="data-table",
        children=[
            html.Thead(html.Tr([html.Th("Artifact"), html.Th("Endpoint"), html.Th("Action")])),
            html.Tbody(
                [
                    html.Tr(
                        [
                            html.Td(label),
                            html.Td(html.Code(url)),
                            html.Td(
                                html.A(
                                    "Download", href=url, target="_blank", className="btn-secondary"
                                )
                            ),
                        ]
                    )
                    for label, url in rows
                ]
            ),
        ],
    )

    fc = stations_geojson(geo_mode, station_key)
    inspector = json.dumps(
        {
            "mode": geo_mode,
            "feature_count": len(fc.get("features", [])),
            "sse_endpoint": f"/stream/weather?station={station_key}&mode=normal",
            "sample": fc["features"][0] if fc.get("features") else None,
        },
        indent=2,
    )
    return temp_str, source_str, rh_str, wind_str, precip_str, map_fig, chart_fig, table, inspector


if HAS_OL and HAS_EC:

    @app.callback(
        Output("kpi-temp", "children"),
        Output("kpi-source", "children"),
        Output("kpi-rh", "children"),
        Output("kpi-wind", "children"),
        Output("kpi-precip", "children"),
        Output("weather-vector", "data"),
        Output("weather-chart", "option"),
        Output("download-links", "children"),
        Output("geojson-inspector", "children"),
        Input("station-select", "value"),
        Input("days-select", "value"),
        Input("geo-mode-select", "value"),
        Input("chart-mode-select", "value"),
        Input("refresh-btn", "n_clicks"),
    )
    def refresh_observatory(
        station_key: str,
        days: int,
        geo_mode: str,
        chart_mode: str,
        _clicks: int,
    ):
        values = _refresh_weather_values(station_key, days, geo_mode, chart_mode)
        (
            temp_str,
            source_str,
            rh_str,
            wind_str,
            precip_str,
            _map_fig,
            chart_fig,
            table,
            inspector,
        ) = values
        fc = stations_geojson(geo_mode, station_key)
        return temp_str, source_str, rh_str, wind_str, precip_str, fc, chart_fig, table, inspector

elif HAS_OL:

    @app.callback(
        Output("kpi-temp", "children"),
        Output("kpi-source", "children"),
        Output("kpi-rh", "children"),
        Output("kpi-wind", "children"),
        Output("kpi-precip", "children"),
        Output("weather-vector", "data"),
        Output("weather-chart", "figure"),
        Output("download-links", "children"),
        Output("geojson-inspector", "children"),
        Input("station-select", "value"),
        Input("days-select", "value"),
        Input("geo-mode-select", "value"),
        Input("chart-mode-select", "value"),
        Input("refresh-btn", "n_clicks"),
    )
    def refresh_observatory(
        station_key: str,
        days: int,
        geo_mode: str,
        chart_mode: str,
        _clicks: int,
    ):
        values = _refresh_weather_values(station_key, days, geo_mode, chart_mode)
        (
            temp_str,
            source_str,
            rh_str,
            wind_str,
            precip_str,
            _map_fig,
            chart_fig,
            table,
            inspector,
        ) = values
        fc = stations_geojson(geo_mode, station_key)
        return temp_str, source_str, rh_str, wind_str, precip_str, fc, chart_fig, table, inspector

elif HAS_EC:

    @app.callback(
        Output("kpi-temp", "children"),
        Output("kpi-source", "children"),
        Output("kpi-rh", "children"),
        Output("kpi-wind", "children"),
        Output("kpi-precip", "children"),
        Output("weather-map", "figure"),
        Output("weather-chart", "option"),
        Output("download-links", "children"),
        Output("geojson-inspector", "children"),
        Input("station-select", "value"),
        Input("days-select", "value"),
        Input("geo-mode-select", "value"),
        Input("chart-mode-select", "value"),
        Input("refresh-btn", "n_clicks"),
    )
    def refresh_observatory(
        station_key: str,
        days: int,
        geo_mode: str,
        chart_mode: str,
        _clicks: int,
    ):
        values = _refresh_weather_values(station_key, days, geo_mode, chart_mode)
        temp_str, source_str, rh_str, wind_str, precip_str, map_fig, chart_fig, table, inspector = (
            values
        )
        return (
            temp_str,
            source_str,
            rh_str,
            wind_str,
            precip_str,
            map_fig,
            chart_fig,
            table,
            inspector,
        )

else:

    @app.callback(
        Output("kpi-temp", "children"),
        Output("kpi-source", "children"),
        Output("kpi-rh", "children"),
        Output("kpi-wind", "children"),
        Output("kpi-precip", "children"),
        Output("weather-map", "figure"),
        Output("weather-chart", "figure"),
        Output("download-links", "children"),
        Output("geojson-inspector", "children"),
        Input("station-select", "value"),
        Input("days-select", "value"),
        Input("geo-mode-select", "value"),
        Input("chart-mode-select", "value"),
        Input("refresh-btn", "n_clicks"),
    )
    def refresh_observatory(
        station_key: str,
        days: int,
        geo_mode: str,
        chart_mode: str,
        _clicks: int,
    ):
        return _refresh_weather_values(station_key, days, geo_mode, chart_mode)


@app.callback(
    Output("weather-log-stream", "url"),
    Input("station-select", "value"),
    Input("stream-mode-select", "value"),
)
def update_weather_stream_url(station_key: str, mode: str) -> str:
    return f"/stream/weather?station={station_key}&mode={mode}"


@app.callback(
    Output("weather-stream-status", "children"),
    Output("weather-stream-status", "className"),
    Output("weather-stream-stats", "children"),
    Input("weather-log-stream", "status"),
    Input("weather-log-stream", "stats"),
    Input("weather-log-stream", "last_cursor"),
)
def update_stream_status(
    status: str | None,
    stats: dict | None,
    last_cursor: str | None,
) -> tuple[str, str, list]:
    stats = stats or {}
    state = status or "idle"
    live_class = "pill pill-live" if state in {"streaming", "connecting"} else "pill pill-warn"
    received = stats.get("received", 0)
    buffered = stats.get("buffered", 0)
    dropped = stats.get("dropped", 0)
    parse_errors = stats.get("parseErrors", 0)
    bytes_received = stats.get("bytes", 0)
    cursor = last_cursor or "—"

    stats_children = [
        html.Span(f"{received:,} frames", className="stream-stat"),
        html.Span(f"{buffered:,} / 500 buffered", className="stream-stat"),
        html.Span(f"{dropped:,} dropped", className="stream-stat"),
        html.Span(f"{parse_errors:,} parse errors", className="stream-stat"),
        html.Span(f"{bytes_received:,} bytes", className="stream-stat"),
        html.Span(f"cursor {cursor}", className="stream-stat"),
    ]
    return state, live_class, stats_children


clientside_callback(
    """
    (theme) => {
        const allowed = ['berry', 'light', 'dark', 'ocean'];
        const selected = allowed.includes(theme) ? theme : 'berry';
        document.documentElement.dataset.theme = selected;
        return `app-shell weather-theme-${selected}`;
    }
    """,
    Output("weather-app", "className"),
    Input("weather-theme-select", "value"),
)


if __name__ == "__main__":
    app.run(
        debug=os.environ.get("WEATHER_DEBUG", "true").lower() == "true",
        port=int(os.environ.get("WEATHER_PORT", "8050")),
    )

"""AeroScope scientific engineering and streaming demonstration."""

from __future__ import annotations

import csv
import io
import json
import math
import os
import time

from dash import Dash, Input, Output, State, ctx, dcc, html
from flask import Response, request

try:
    from dash_streams import LogStream, SseEvent, format_sse

    HAS_STREAMS = True
except ImportError:
    HAS_STREAMS = False


PAGES = [
    ("overview", "01", "Overview"),
    ("model", "02", "Simulation"),
    ("spatial", "03", "Spatial model"),
    ("telemetry", "04", "Live telemetry"),
    ("deliver", "05", "Results"),
]

STATIONS = [
    {"name": "Himalaya Core", "lat": 31.6, "lon": 78.4, "alt": 4200},
    {"name": "Alpine Ridge", "lat": 46.8, "lon": 9.8, "alt": 2600},
    {"name": "Pacific Array", "lat": 36.2, "lon": -122.8, "alt": -120},
    {"name": "Atlantic Borehole", "lat": 56.1, "lon": -34.2, "alt": -850},
]


def create_app() -> Dash:
    app = Dash(__name__, suppress_callback_exceptions=True, assets_folder="assets")
    app.title = "AeroScope | Engineering Simulation"

    register_routes(app)
    app.layout = app_layout()
    register_callbacks(app)
    return app


def app_layout() -> html.Div:
    return html.Div(
        id="scope-app",
        className="scope-app scope-theme-midnight",
        children=[
            dcc.Location(id="scope-location", refresh=False),
            dcc.Store(id="scope-page-store", data="overview"),
            dcc.Store(id="scope-theme-store", data="midnight", storage_type="local"),
            dcc.Store(
                id="scope-simulation-store",
                data={"angle": 6, "velocity": 42, "density": "balanced", "status": "ready"},
            ),
            dcc.Download(id="scope-download"),
            html.Aside(
                className="scope-sidebar",
                children=[
                    html.Div(
                        className="scope-brand",
                        children=[
                            html.Div(
                                className="scope-brand-mark",
                                children=html.Span("AS"),
                            ),
                            html.Div(
                                [
                                    html.Div("AEROSCOPE", className="scope-brand-name"),
                                    html.Div("ENGINEERING LAB", className="scope-brand-kicker"),
                                ]
                            ),
                        ],
                    ),
                    html.Nav(
                        className="scope-nav",
                        children=[
                            dcc.Link(
                                href="/" if route == "overview" else f"/{route}",
                                className="scope-nav-item",
                                id=f"scope-nav-{route}",
                                children=[
                                    html.Span(number, className="scope-nav-number"),
                                    html.Span(label, className="scope-nav-label"),
                                ],
                            )
                            for route, number, label in PAGES
                        ],
                    ),
                    html.Div(
                        className="scope-sidebar-status",
                        children=[
                            html.Div("WORKSPACE", className="scope-kicker"),
                            html.Div(
                                [
                                    html.Span(className="scope-status-dot"),
                                    html.Span("Engineering node"),
                                ],
                                className="scope-status",
                            ),
                        ],
                    ),
                ],
            ),
            html.Main(
                className="scope-main",
                children=[
                    html.Header(
                        className="scope-topbar",
                        children=[
                            html.Div(
                                [
                                    html.Div("AEROSPACE / GEOSPATIAL", className="scope-kicker"),
                                    html.Div(
                                        "Digital Engineering Console",
                                        className="scope-project",
                                    ),
                                ]
                            ),
                            html.Div(
                                className="scope-top-actions",
                                children=[
                                    dcc.Dropdown(
                                        id="scope-theme-select",
                                        className="scope-theme-select",
                                        value="midnight",
                                        clearable=False,
                                        searchable=False,
                                        options=[
                                            {"label": "Midnight Cyan", "value": "midnight"},
                                            {"label": "Aurora Violet", "value": "aurora"},
                                            {"label": "Deep Ocean", "value": "ocean"},
                                            {"label": "Solar Amber", "value": "solar"},
                                            {"label": "Polar Light", "value": "polar"},
                                        ],
                                        style={"width": "168px"},
                                    ),
                                    html.Div(
                                        [
                                            html.Span(className="scope-status-dot"),
                                            html.Span("LIVE"),
                                        ],
                                        className="scope-live",
                                    ),
                                    html.Div(id="scope-clock", className="scope-clock"),
                                ],
                            ),
                        ],
                    ),
                    html.Div(id="scope-page", className="scope-page"),
                ],
            ),
        ],
    )


def register_routes(app: Dash) -> None:
    @app.server.route("/health")
    def health():
        return {
            "status": "ok",
            "service": "aeroscope-engineering",
            "dash_streams": HAS_STREAMS,
        }

    @app.server.route("/api/aeroscope/snapshot")
    def snapshot():
        limit = min(100, max(1, int(request.args.get("limit", "20") or "20")))
        now = int(time.time() * 1000)
        rows = [
            {
                "seq": index,
                "ts": now - (limit - index) * 100,
                "station": STATIONS[(index - 1) % len(STATIONS)]["name"],
                "temperature": round(18.0 + 4 * math.sin(index / 7), 2),
                "pressure": round(101.2 + 1.8 * math.cos(index / 11), 2),
                "vibration": round(abs(math.sin(index / 5)) * 0.42, 3),
                "severity": "WARN" if index % 17 == 0 else "INFO",
            }
            for index in range(1, limit + 1)
        ]
        return {"frames": rows, "received": len(rows), "transport": "poll", "ts": now}

    @app.server.route("/stream/aeroscope")
    def engineering_stream() -> Response:
        cursor = int(request.args.get("cursor", "0") or "0")
        mode = request.args.get("mode", "normal")
        count = 5000 if mode == "burst" else 500
        delay = 0.0 if mode == "burst" else 0.025

        def generate():
            for local_index in range(1, count + 1):
                seq = cursor + local_index
                station = STATIONS[(seq - 1) % len(STATIONS)]
                payload = {
                    "seq": seq,
                    "ts": int(time.time() * 1000),
                    "station": station["name"],
                    "lat": station["lat"],
                    "lon": station["lon"],
                    "altitude_m": station["alt"],
                    "temperature_c": round(18.0 + 4 * math.sin(seq / 7), 2),
                    "pressure_kpa": round(101.2 + 1.8 * math.cos(seq / 11), 2),
                    "vibration_g": round(abs(math.sin(seq / 5)) * 0.42, 3),
                    "severity": "WARN" if seq % 97 == 0 else "INFO",
                }
                if HAS_STREAMS:
                    yield format_sse(SseEvent(id=str(seq), event="engineering", data=payload))
                else:
                    yield f"data: {json.dumps(payload)}\n\n"
                if delay:
                    time.sleep(delay)

        return Response(generate(), mimetype="text/event-stream")


def register_callbacks(app: Dash) -> None:
    # Compatibility aliases for browser tabs opened during earlier app revisions.
    # Dash callbacks are session-bound to the component layout loaded in that tab,
    # so stale intervals must not produce server 500 responses after a hot rename.
    @app.callback(
        Output("hy-global-clock", "children"),
        Input("hy-clock", "n_intervals"),
    )
    def legacy_hydra_clock(n_intervals):
        return time.strftime("%H:%M:%S UTC")

    @app.callback(
        Output("hy-page", "children"),
        Output("hy-workflow-step", "data"),
        Input("hy-location", "pathname"),
    )
    def legacy_hydra_page(pathname):
        route = (pathname or "/").strip("/") or "overview"
        return overview_page(), route

    @app.callback(
        Output("comparison-poll-output", "children"),
        Input("comparison-poll", "n_intervals"),
    )
    def legacy_comparison_poll(n_intervals):
        return f"poll {n_intervals}\nLegacy tab compatibility"

    @app.callback(
        Output("scope-page", "children"),
        Input("scope-location", "pathname"),
    )
    def render_page(pathname):
        route = (pathname or "/").strip("/") or "overview"
        route_names = {item[0] for item in PAGES}
        route = route if route in route_names else "overview"
        try:
            if route == "overview":
                content = overview_page()
            elif route == "model":
                content = model_page()
            elif route == "spatial":
                content = spatial_page()
            elif route == "telemetry":
                content = telemetry_page()
            else:
                content = deliver_page()
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            import traceback

            traceback.print_exc()
            content = html.Div(
                [
                    html.H1("Page rendering paused"),
                    html.P(str(exc)),
                ],
                className="scope-error",
            )
        return content

    @app.callback(
        Output("scope-theme-store", "data"),
        Input("scope-theme-select", "value"),
        prevent_initial_call=True,
    )
    def save_theme(theme):
        return theme or "midnight"

    @app.callback(
        Output("scope-app", "className"),
        Output("scope-theme-select", "value"),
        Input("scope-theme-store", "data"),
    )
    def apply_theme(theme):
        theme = theme or "midnight"
        return f"scope-app scope-theme-{theme}", theme

    @app.callback(
        Output("scope-clock", "children"),
        Input("scope-clock-tick", "n_intervals"),
    )
    def clock(n_intervals):
        return time.strftime("%H:%M:%S UTC")

    @app.callback(
        Output("scope-model-figure", "figure"),
        Output("scope-lift-value", "children"),
        Output("scope-drag-value", "children"),
        Output("scope-stability-value", "children"),
        Output("scope-simulation-store", "data"),
        Output("scope-angle", "value"),
        Output("scope-velocity", "value"),
        Output("scope-density", "value"),
        Input("scope-run-simulation", "n_clicks"),
        Input("scope-reset-model", "n_clicks"),
        State("scope-angle", "value"),
        State("scope-velocity", "value"),
        State("scope-density", "value"),
        prevent_initial_call=True,
    )
    def run_model(run_clicks, reset_clicks, angle, velocity, density):
        if ctx.triggered_id == "scope-reset-model":
            angle = 6
            velocity = 42
            density = "balanced"
        else:
            angle = 6 if angle is None else float(angle)
            velocity = 42 if velocity is None else float(velocity)
            density = density or "balanced"

        figure = build_wing_figure(angle, velocity, density)
        angle_rad = math.radians(angle)
        lift = 0.012 * velocity**2 * math.sin(2 * angle_rad)
        drag = 0.004 * velocity**2 * (0.24 + abs(angle_rad))
        stability = max(0.0, 100 - abs(angle - 6) * 2.4 - drag * 0.04)
        state = {
            "angle": angle,
            "velocity": velocity,
            "density": density,
            "status": "complete",
        }
        return (
            figure,
            f"{lift:.2f} kN",
            f"{drag:.2f} kN",
            f"{stability:.1f}%",
            state,
            angle,
            velocity,
            density,
        )

    @app.callback(
        Output("scope-poll-output", "children"),
        Input("scope-poll-tick", "n_intervals"),
    )
    def poll_snapshot(n_intervals):
        now = int(time.time() * 1000)
        station = STATIONS[n_intervals % len(STATIONS)]
        temperature = round(18.0 + 4 * math.sin(n_intervals / 7), 2)
        pressure = round(101.2 + 1.8 * math.cos(n_intervals / 11), 2)
        return (
            f"snapshot {n_intervals:04d}\n"
            f"station: {station['name']}\n"
            f"temperature: {temperature:.2f} C\n"
            f"pressure: {pressure:.2f} kPa\n"
            f"timestamp: {now}"
        )

    @app.callback(
        Output("scope-browser-status", "children"),
        Input("scope-browser-stream", "status"),
        Input("scope-browser-stream", "stats"),
        Input("scope-browser-stream", "last_cursor"),
    )
    def browser_status(status, stats, last_cursor):
        if not stats:
            return "Connecting to sensor stream..."
        return (
            f"{str(status).upper()}  |  "
            f"{stats.get('received', 0):,} received  |  "
            f"{stats.get('dropped', 0):,} dropped  |  "
            f"{stats.get('buffered', 0):,} retained"
        )

    @app.callback(
        Output("scope-stream-mode", "data"),
        Input("scope-stream-normal", "n_clicks"),
        Input("scope-stream-burst", "n_clicks"),
    )
    def stream_mode(normal_clicks, burst_clicks):
        if ctx.triggered_id == "scope-stream-burst":
            return "burst"
        return "normal"

    @app.callback(
        Output("scope-browser-stream", "url"),
        Input("scope-stream-mode", "data"),
    )
    def stream_url(mode):
        return f"/stream/aeroscope?mode={mode or 'normal'}"

    @app.callback(
        Output("scope-download", "data"),
        Input("scope-export-csv", "n_clicks"),
        prevent_initial_call=True,
    )
    def export_results(n_clicks):
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["station", "latitude", "longitude", "altitude_m"])
        for station in STATIONS:
            writer.writerow(
                [station["name"], station["lat"], station["lon"], station["alt"]]
            )
        return dcc.send_string(buffer.getvalue(), "aeroscope_stations.csv")


def page_header(index: str, eyebrow: str, title: str, description: str) -> html.Header:
    return html.Header(
        className="scope-page-header",
        children=[
            html.Div(
                [
                    html.Span(index, className="scope-page-index"),
                    html.Span(eyebrow, className="scope-kicker"),
                ],
                className="scope-page-meta",
            ),
            html.Div(
                [
                    html.H1(title, className="scope-title"),
                    html.P(description, className="scope-description"),
                ]
            ),
        ],
    )


def workflow_controls(current: str) -> html.Div:
    names = [item[0] for item in PAGES]
    index = names.index(current)
    parts = []
    if index > 0:
        previous = names[index - 1]
        href = "/" if previous == "overview" else f"/{previous}"
        parts.append(dcc.Link("Back", href=href, className="scope-btn scope-btn-secondary"))
    if index + 1 < len(names):
        following = names[index + 1]
        parts.append(
            dcc.Link(
                "Continue",
                href=f"/{following}",
                className="scope-btn scope-btn-primary",
            )
        )
    return html.Div(parts, className="scope-workflow-controls")


def overview_page() -> html.Section:
    return html.Section(
        className="scope-page-inner",
        children=[
            page_header(
                "01",
                "SYSTEM OVERVIEW",
                "Engineering decisions in one live environment.",
                "Configure a CFD-inspired wing model, inspect a spatial field, "
                "ingest high-rate telemetry, and export results.",
            ),
            html.Div(
                className="scope-hero",
                children=[
                    html.Div(
                        className="scope-hero-copy",
                        children=[
                            html.Span("DIGITAL ENGINEERING WORKSPACE", className="scope-pill"),
                            html.H2("From parameter study to field operations."),
                            html.P(
                                "AeroScope connects a configurable simulation, GIS stations, "
                                "CAD-style 3D meshes, and browser-side telemetry in one workflow."
                            ),
                            dcc.Link(
                                "Configure simulation",
                                href="/model",
                                className="scope-btn scope-btn-primary",
                            ),
                        ],
                    ),
                    html.Div(
                        className="scope-hero-visual",
                        children=[
                            html.Div("A", className="scope-hero-letter"),
                            html.Div(className="scope-orbit scope-orbit-a"),
                            html.Div(className="scope-orbit scope-orbit-b"),
                        ],
                    ),
                ],
            ),
            html.Div(
                className="scope-metric-grid",
                children=[
                    metric_card("1", "parametric model", "Wing surface"),
                    metric_card("4", "spatial stations", "Global field"),
                    metric_card("5,000", "burst frames", "Browser ingestion"),
                ],
            ),
            workflow_controls("overview"),
            dcc.Interval(id="scope-clock-tick", interval=1000, n_intervals=0),
        ],
    )


def model_page() -> html.Section:
    initial = build_wing_figure(6, 42, "balanced")
    return html.Section(
        className="scope-page-inner",
        children=[
            page_header(
                "02",
                "PARAMETER STUDY",
                "Configure and run a wing model.",
                "Change angle of attack, inlet velocity, and mesh density. "
                "Results update from a deterministic engineering model.",
            ),
            html.Div(
                className="scope-model-layout",
                children=[
                    html.Div(
                        className="scope-control-panel",
                        children=[
                            html.Div("DESIGN VARIABLES", className="scope-kicker"),
                            html.Label("Angle of attack", className="scope-control-label"),
                            dcc.Slider(
                                id="scope-angle",
                                min=-5,
                                max=18,
                                step=1,
                                value=6,
                                marks={-5: "-5", 0: "0", 6: "6", 12: "12", 18: "18"},
                                className="scope-slider",
                            ),
                            html.Label("Inlet velocity (m/s)", className="scope-control-label"),
                            dcc.Slider(
                                id="scope-velocity",
                                min=10,
                                max=90,
                                step=2,
                                value=42,
                                marks={10: "10", 42: "42", 70: "70", 90: "90"},
                                className="scope-slider",
                            ),
                            html.Label("Mesh density", className="scope-control-label"),
                            dcc.Dropdown(
                                id="scope-density",
                                value="balanced",
                                clearable=False,
                                options=[
                                    {"label": "Coarse", "value": "coarse"},
                                    {"label": "Balanced", "value": "balanced"},
                                    {"label": "Fine", "value": "fine"},
                                ],
                                className="scope-control-dropdown",
                            ),
                            html.Div(
                                [
                                    html.Button(
                                        "Run study",
                                        id="scope-run-simulation",
                                        n_clicks=0,
                                        className="scope-btn scope-btn-primary",
                                    ),
                                    html.Button(
                                        "Reset",
                                        id="scope-reset-model",
                                        n_clicks=0,
                                        className="scope-btn scope-btn-secondary",
                                    ),
                                ],
                                className="scope-button-row",
                            ),
                        ],
                    ),
                    html.Div(
                        className="scope-visual-panel",
                        children=[
                            html.Div(
                                className="scope-panel-head",
                                children=[
                                    html.Div("PARAMETRIC WING MESH", className="scope-kicker"),
                                    html.Div("CAD / CFD VIEW", className="scope-tag"),
                                ],
                            ),
                            dcc.Graph(
                                id="scope-model-figure",
                                figure=initial,
                                config={"responsive": True, "displayModeBar": True},
                                className="scope-3d",
                            ),
                        ],
                    ),
                    html.Aside(
                        className="scope-result-panel",
                        children=[
                            html.Div("RESULTS", className="scope-kicker"),
                            metric_card(
                                "0.00 kN",
                                "Lift estimate",
                                "Run study",
                                value_id="scope-lift-value",
                            ),
                            metric_card(
                                "0.00 kN",
                                "Drag estimate",
                                "Run study",
                                value_id="scope-drag-value",
                            ),
                            metric_card(
                                "100.0%",
                                "Stability",
                                "Baseline",
                                value_id="scope-stability-value",
                            ),
                        ],
                    ),
                ],
            ),
            workflow_controls("model"),
        ],
    )


def spatial_page() -> html.Section:
    figure = build_spatial_figure()
    return html.Section(
        className="scope-page-inner",
        children=[
            page_header(
                "03",
                "SPATIAL ENGINEERING",
                "Connect terrain and sensor geometry.",
                "Inspect synthetic terrain, station coordinates, altitude, and "
                "borehole depth in an interactive 3D field.",
            ),
            html.Div(
                className="scope-spatial-layout",
                children=[
                    html.Div(
                        className="scope-spatial-visual",
                        children=[
                            dcc.Graph(
                                id="scope-spatial-figure",
                                figure=figure,
                                config={"responsive": True, "displayModeBar": True},
                                className="scope-spatial-graph",
                            )
                        ],
                    ),
                    html.Aside(
                        className="scope-spatial-inspector",
                        children=[
                            html.Div("FIELD STATIONS", className="scope-kicker"),
                            *[
                                html.Div(
                                    [
                                        html.Div(station["name"], className="scope-station-name"),
                                        html.Div(
                                            f"{station['lat']:.1f}, {station['lon']:.1f}",
                                            className="scope-station-coordinates",
                                        ),
                                        html.Div(
                                            f"{abs(station['alt'])} m",
                                            className="scope-station-altitude",
                                        ),
                                    ],
                                    className="scope-station",
                                )
                                for station in STATIONS
                            ],
                        ],
                    ),
                ],
            ),
            workflow_controls("spatial"),
        ],
    )


def telemetry_page() -> html.Section:
    stream = (
        LogStream(
            id="scope-browser-stream",
            url="/stream/aeroscope?mode=normal",
            format="ndjson",
            max_items=300,
            max_bytes=2 * 1024 * 1024,
            overflow_policy="drop-oldest",
            throttle_ms=500,
            height="420px",
        )
        if HAS_STREAMS
        else html.Div("dash-streams is unavailable", className="scope-unavailable")
    )
    return html.Section(
        className="scope-page-inner",
        children=[
            page_header(
                "04",
                "LIVE OPERATIONS",
                "Compare polling and browser-side ingestion.",
                "Monitor a low-rate snapshot and a high-rate sensor burst "
                "through independent delivery paths.",
            ),
            html.Div(
                className="scope-telemetry-layout",
                children=[
                    html.Div(
                        className="scope-poll-panel",
                        children=[
                            html.Div("POLL SNAPSHOT", className="scope-kicker"),
                            html.Pre(id="scope-poll-output", className="scope-code"),
                            dcc.Interval(id="scope-poll-tick", interval=1000, n_intervals=0),
                        ],
                    ),
                    html.Div(
                        className="scope-stream-panel",
                        children=[
                            html.Div(
                                className="scope-stream-toolbar",
                                children=[
                                    html.Div("BROWSER TELEMETRY", className="scope-kicker"),
                                    html.Div(
                                        [
                                            html.Button(
                                                "Normal",
                                                id="scope-stream-normal",
                                                n_clicks=0,
                                                className="scope-mini-btn",
                                            ),
                                            html.Button(
                                                "5,000-frame burst",
                                                id="scope-stream-burst",
                                                n_clicks=0,
                                                className="scope-mini-btn",
                                            ),
                                        ],
                                        className="scope-stream-buttons",
                                    ),
                                ],
                            ),
                            dcc.Store(id="scope-stream-mode", data="normal"),
                            html.Div(id="scope-browser-status", className="scope-stream-status"),
                            stream,
                        ],
                    ),
                ],
            ),
            workflow_controls("telemetry"),
        ],
    )


def deliver_page() -> html.Section:
    return html.Section(
        className="scope-page-inner",
        children=[
            page_header(
                "05",
                "RESULTS AND DEPLOYMENT",
                "Package the engineering workspace.",
                "Review the model, export station results, and use the "
                "production deployment baseline.",
            ),
            html.Div(
                className="scope-deliver-grid",
                children=[
                    html.Div(
                        className="scope-deliver-panel",
                        children=[
                            html.Div("EXPORT", className="scope-kicker"),
                            html.H2("Station and geometry data"),
                            html.P("Download the current synthetic station network as CSV."),
                            html.Button(
                                "Export station CSV",
                                id="scope-export-csv",
                                n_clicks=0,
                                className="scope-btn scope-btn-primary",
                            ),
                        ],
                    ),
                    html.Div(
                        className="scope-deliver-panel",
                        children=[
                            html.Div("DEPLOYMENT", className="scope-kicker"),
                            html.Pre(
                                "DASH_STREAMS_DEMO=comparison\n"
                                "docker compose up --build\n"
                                "curl http://localhost:8055/health",
                                className="scope-terminal",
                            ),
                        ],
                    ),
                    html.Div(
                        className="scope-deliver-panel",
                        children=[
                            html.Div("PRODUCTION CHECK", className="scope-kicker"),
                            deployment_check("Gunicorn workers", "2"),
                            deployment_check("SSE health probe", "/health"),
                            deployment_check("Ring buffer", "300 frames"),
                            deployment_check("Overflow", "drop-oldest"),
                        ],
                    ),
                ],
            ),
            html.Div(
                className="scope-decision",
                children=[
                    html.Div("ARCHITECTURE", className="scope-kicker"),
                    html.H2("Keep high-rate payloads in the browser."),
                    html.P(
                        "Use polling for snapshots, Dash streaming callbacks "
                        "for application-generated "
                        "incremental results, WebSockets for bidirectional interaction, and "
                        "dash-streams for sustained high-volume scientific ingestion."
                    ),
                ],
            ),
            workflow_controls("deliver"),
        ],
    )


def metric_card(
    value: str,
    label: str,
    detail: str,
    value_id: str | None = None,
) -> html.Div:
    value_props = {"id": value_id} if value_id else {}
    return html.Div(
        [
            html.Div(value, className="scope-metric-value", **value_props),
            html.Div(label, className="scope-metric-label"),
            html.Div(detail, className="scope-metric-detail"),
        ],
        className="scope-metric-card",
    )


def deployment_check(label: str, value: str) -> html.Div:
    return html.Div(
        [html.Span(label), html.Strong(value)],
        className="scope-deploy-check",
    )


def build_wing_figure(angle: float, velocity: float, density: str) -> dict:
    resolution = {"coarse": 8, "balanced": 12, "fine": 18}[density]
    angle_factor = math.radians(angle)
    x_values = []
    y_values = []
    z_values = []
    intensity = []
    for i in range(resolution):
        for j in range(resolution):
            span = (j / (resolution - 1) - 0.5) * 10
            chord = i / (resolution - 1)
            thickness = 0.45 * math.sin(math.pi * chord)
            camber = 0.12 * chord * (1 - chord)
            x = chord * 7 - 3.5
            y = span
            z = camber + thickness * (1 if j % 2 == 0 else -1)
            z += x * math.tan(angle_factor) * 0.28
            pressure = velocity * (0.55 + thickness)
            x_values.append(x)
            y_values.append(y)
            z_values.append(z)
            intensity.append(pressure)

    i_list = []
    j_list = []
    k_list = []
    for row in range(resolution - 1):
        for column in range(resolution - 1):
            base = row * resolution + column
            i_list.extend([base, base + 1])
            j_list.extend([base + 1, base + resolution])
            k_list.extend([base + resolution, base + resolution + 1])

    return {
        "data": [
            {
                "type": "mesh3d",
                "x": x_values,
                "y": y_values,
                "z": z_values,
                "i": i_list,
                "j": j_list,
                "k": k_list,
                "intensity": intensity,
                "colorscale": "Cividis",
                "flatshading": True,
                "lighting": {
                    "ambient": 0.55,
                    "diffuse": 0.8,
                    "roughness": 0.35,
                    "specular": 0.5,
                },
                "lightposition": {"x": 100, "y": 200, "z": 300},
                "showscale": True,
                "colorbar": {"title": "Pressure"},
                "name": "Wing pressure field",
            }
        ],
        "layout": {
            "paper_bgcolor": "rgba(0,0,0,0)",
            "plot_bgcolor": "rgba(0,0,0,0)",
            "font": {"color": "#b9c6dc", "family": "Manrope, sans-serif"},
            "margin": {"l": 0, "r": 0, "t": 0, "b": 0},
            "scene": {
                "bgcolor": "rgba(0,0,0,0)",
                "xaxis": {"title": "Chord", "gridcolor": "#26364d"},
                "yaxis": {"title": "Span", "gridcolor": "#26364d"},
                "zaxis": {"title": "Thickness", "gridcolor": "#26364d"},
                "camera": {"eye": {"x": 1.5, "y": 1.3, "z": 0.9}},
                "aspectmode": "cube",
            },
        },
    }


def build_spatial_figure() -> dict:
    surface_x = []
    surface_y = []
    surface_z = []
    for x_index in range(18):
        row_x = []
        row_y = []
        row_z = []
        lon = -125 + x_index * 8
        for y_index in range(18):
            lat = 28 + y_index * 2
            elevation = (
                1.2
                + math.sin(x_index / 2.4) * 0.8
                + math.cos(y_index / 2.1) * 0.6
            )
            row_x.append(lon)
            row_y.append(lat)
            row_z.append(elevation)
        surface_x.append(row_x)
        surface_y.append(row_y)
        surface_z.append(row_z)

    traces = [
        {
            "type": "surface",
            "x": surface_x,
            "y": surface_y,
            "z": surface_z,
            "colorscale": "Ice",
            "opacity": 0.72,
            "showscale": False,
            "name": "Terrain",
        }
    ]
    for station in STATIONS:
        traces.append(
            {
                "type": "scatter3d",
                "mode": "markers",
                "name": station["name"],
                "x": [station["lon"]],
                "y": [station["lat"]],
                "z": [abs(station["alt"]) / 1000],
                "text": [station["name"]],
                "marker": {
                    "size": 8,
                    "color": abs(station["alt"]),
                    "colorscale": "Cividis",
                    "colorbar": {"title": "Altitude"} if station == STATIONS[-1] else None,
                },
            }
        )

    return {
        "data": traces,
        "layout": {
            "paper_bgcolor": "rgba(0,0,0,0)",
            "plot_bgcolor": "rgba(0,0,0,0)",
            "font": {"color": "#b9c6dc", "family": "Manrope, sans-serif"},
            "margin": {"l": 0, "r": 0, "t": 0, "b": 0},
            "scene": {
                "bgcolor": "rgba(0,0,0,0)",
                "xaxis": {"title": "Longitude", "gridcolor": "#26364d"},
                "yaxis": {"title": "Latitude", "gridcolor": "#26364d"},
                "zaxis": {"title": "Elevation", "gridcolor": "#26364d"},
                "camera": {"eye": {"x": 1.4, "y": 1.4, "z": 0.9}},
                "aspectmode": "cube",
            },
            "legend": {"x": 0.01, "y": 0.98, "bgcolor": "rgba(9,18,33,0.8)"},
        },
    }


app = create_app()


if __name__ == "__main__":
    app.run(
        host=os.environ.get("DASH_HOST", "127.0.0.1"),
        port=int(os.environ.get("WEATHER_PORT", os.environ.get("PORT", "8050"))),
        debug=os.environ.get("DASH_DEBUG", "false").lower() == "true",
    )

"""Aero-FinTech Digital Thread Workbench."""

from __future__ import annotations

import json
import os
import time

import plotly.graph_objects as go
from dash import Dash, Input, Output, State, dcc, html, no_update
from flask import Response

try:
    from dash_streams import LogStream, SseEvent, format_sse

    HAS_STREAMS = True
except ImportError:
    HAS_STREAMS = False

try:
    import dash_openlayers as dol

    HAS_OPENLAYERS = True
except ImportError:
    dol = None
    HAS_OPENLAYERS = False

try:
    import dash_echartsx as dex

    HAS_ECHARTSX = True
except ImportError:
    dex = None
    HAS_ECHARTSX = False

try:
    from .generators import (
        chord_bending_profiles,
        monte_carlo,
        payload_hash,
        route_result,
        simulation_results,
        wing_mesh,
        wing_results,
    )
except ImportError:
    from generators import (
        chord_bending_profiles,
        monte_carlo,
        payload_hash,
        route_result,
        simulation_results,
        wing_mesh,
        wing_results,
    )


PAGES = [
    ("geometry", "01", "Wing geometry"),
    ("simulation", "02", "Aerodynamics"),
    ("route", "03", "Route logistics"),
    ("finance", "04", "Fleet economics"),
    ("audit", "05", "Executive audit"),
    ("docs", "06", "Platform guide"),
]

AIRPORTS = {
    "BOM": {"name": "Mumbai", "lat": 19.088, "lon": 72.867},
    "LHR": {"name": "London Heathrow", "lat": 51.47, "lon": -0.454},
    "JFK": {"name": "New York JFK", "lat": 40.641, "lon": -73.778},
    "NRT": {"name": "Tokyo Narita", "lat": 35.772, "lon": 140.392},
    "SIN": {"name": "Singapore Changi", "lat": 1.364, "lon": 103.991},
    "DXB": {"name": "Dubai", "lat": 25.253, "lon": 55.364},
}


def create_app() -> Dash:
    app = Dash(
        __name__,
        suppress_callback_exceptions=True,
        assets_folder="assets",
    )
    app.title = "Aero-FinTech Digital Thread"
    register_routes(app)
    app.layout = app_layout()
    register_callbacks(app)
    return app


def app_layout() -> html.Div:
    return html.Div(
        id="dt-app",
        className="dt-app dt-theme-midnight",
        children=[
            dcc.Location(id="dt-location", refresh=False),
            dcc.Store(
                id="digital-thread-store",
                data=initial_state(),
                storage_type="session",
            ),
            dcc.Store(id="dt-theme-store", data="midnight", storage_type="local"),
            dcc.Store(id="dt-custom-cost-store", data=[]),
            dcc.Store(id="dt-snapshot-store", data=[]),
            dcc.Store(
                id="dt-solver-history",
                data={"iteration": [], "residual": [], "damping": []},
            ),
            dcc.Store(
                id="dt-market-history",
                data={"progress": [], "p10": [], "p50": [], "p90": []},
            ),
            dcc.Download(id="dt-download"),
            html.Aside(
                className="dt-sidebar",
                children=[
                    html.Div(
                        className="dt-brand",
                        children=[
                            html.Div("AT", className="dt-brand-mark"),
                            html.Div(
                                [
                                    html.Div("AERO/FIN", className="dt-brand-name"),
                                    html.Div("DIGITAL THREAD", className="dt-brand-kicker"),
                                ]
                            ),
                        ],
                    ),
                    html.Nav(
                        className="dt-nav",
                        children=[
                            dcc.Link(
                                href="/" if route == "geometry" else f"/{route}",
                                className="dt-nav-item",
                                id=f"dt-nav-{route}",
                                children=[
                                    html.Span(number, className="dt-nav-number"),
                                    html.Div(
                                        [
                                            html.Div(label, className="dt-nav-label"),
                                            html.Div(page_status(route), className="dt-nav-status"),
                                        ]
                                    ),
                                ],
                            )
                            for route, number, label in PAGES
                        ],
                    ),
                    html.Div(
                        className="dt-sidebar-footer",
                        children=[
                            html.Div("DIGITAL THREAD", className="dt-kicker"),
                            html.Div(
                                [
                                    html.Span(className="dt-status-dot"),
                                    html.Span("Session active"),
                                ],
                                className="dt-status",
                            ),
                        ],
                    ),
                ],
            ),
            html.Main(
                className="dt-main",
                children=[
                    html.Header(
                        className="dt-topbar",
                        children=[
                            html.Div(
                                [
                                    html.Div("UHAR MORPHING AIRCRAFT", className="dt-kicker"),
                                    html.Div("Aero-FinTech Workbench", className="dt-project"),
                                ]
                            ),
                            html.Div(
                                className="dt-top-actions",
                                children=[
                                    dcc.Dropdown(
                                        id="dt-theme-select",
                                        className="dt-theme-select",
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
                                            html.Span(className="dt-status-dot"),
                                            html.Span("LIVE"),
                                        ],
                                        className="dt-live",
                                    ),
                                    html.Div(id="dt-clock", className="dt-clock"),
                                ],
                            ),
                        ],
                    ),
                    html.Div(id="dt-stale-banner", className="dt-stale-banner"),
                    html.Div(id="dt-page", className="dt-page"),
                ],
            ),
        ],
    )


def page_status(route: str) -> str:
    return {
        "geometry": "CAD & structure",
        "simulation": "Physics solver",
        "route": "GIS & weather",
        "finance": "NPV & risk",
        "audit": "Governance",
        "docs": "Architecture & API",
    }[route]


def register_routes(app: Dash) -> None:
    @app.server.route("/health")
    def health():
        return {
            "status": "ok",
            "service": "aero-fintech-digital-thread",
            "streams": HAS_STREAMS,
        }

    @app.server.route("/stream/aero-solver")
    def aero_solver() -> Response:
        from flask import request

        try:
            mach = float(request.args.get("mach", "0.79"))
            count = int(request.args.get("iterations", "120"))
        except (TypeError, ValueError):
            return Response("Invalid stream parameters", status=400)
        mach = min(0.86, max(0.72, mach))
        count = min(120, max(1, count))

        def generate():
            for index in range(count):
                progress = (index + 1) / count
                residual = max(1e-6, 0.42 * (1 - progress) ** 2)
                payload = {
                    "iteration": index + 1,
                    "residual_norm": round(residual, 8),
                    "mach": mach,
                    "flutter_damping_ratio": round(0.018 + progress * 0.012, 5),
                    "progress": round(progress * 100, 2),
                }
                if HAS_STREAMS:
                    yield format_sse(
                        SseEvent(id=str(index + 1), event="solver", data=payload)
                    )
                else:
                    yield f"data: {json.dumps(payload)}\n\n"
                time.sleep(0.04)

        return Response(generate(), mimetype="text/event-stream")

    @app.server.route("/stream/market")
    def market_stream() -> Response:
        def generate():
            for index in range(180):
                payload = {
                    "iteration": index + 1,
                    "p10_npv": 185e6 + index * 1.2e6,
                    "p50_npv": 412e6 + index * 0.8e6,
                    "p90_npv": 690e6 + index * 0.5e6,
                    "progress": round((index + 1) / 180 * 100, 2),
                }
                if HAS_STREAMS:
                    yield format_sse(
                        SseEvent(id=str(index + 1), event="market", data=payload)
                    )
                else:
                    yield f"data: {json.dumps(payload)}\n\n"
                time.sleep(0.05)

        return Response(generate(), mimetype="text/event-stream")


def register_callbacks(app: Dash) -> None:
    @app.callback(
        Output("dt-page", "children"),
        Input("dt-location", "pathname"),
    )
    def render_page(pathname):
        route = (pathname or "/").strip("/") or "geometry"
        route_names = {item[0] for item in PAGES}
        route = route if route in route_names else "geometry"
        if route == "geometry":
            return geometry_page()
        if route == "simulation":
            return simulation_page()
        if route == "route":
            return route_page()
        if route == "finance":
            return finance_page()
        if route == "audit":
            return audit_page()
        return docs_page()

    @app.callback(
        Output("dt-theme-store", "data"),
        Input("dt-theme-select", "value"),
        prevent_initial_call=True,
    )
    def save_theme(theme):
        return theme or "midnight"

    @app.callback(
        Output("dt-app", "className"),
        Output("dt-theme-select", "value"),
        Input("dt-theme-store", "data"),
    )
    def apply_theme(theme):
        theme = theme or "midnight"
        return f"dt-app dt-theme-{theme}", theme

    @app.callback(
        Output("dt-clock", "children"),
        Input("dt-clock-tick", "n_intervals"),
    )
    def clock(n_intervals):
        return time.strftime("%H:%M:%S UTC")

    @app.callback(
        Output("dt-solver-stream-chart", "figure"),
        Input("dt-solver-history-tick", "n_intervals"),
        State("digital-thread-store", "data"),
    )
    def solver_stream_chart(n_intervals, state):
        state = state or initial_state()
        iterations = list(range(1, 121))
        residual = [
            max(1e-6, 0.42 * (1 - index / 120) ** 2)
            for index in iterations
        ]
        damping = [
            0.018 + index / 120 * 0.012
            for index in iterations
        ]
        progress = 120
        sim = state.get("step2_sim", {})
        if sim:
            residual = [
                max(1e-6, 0.42 * (1 - index / 120) ** 2)
                for index in iterations
            ]
            damping = [
                sim.get("flutter_margin_pct", 18.4) / 100 * (0.018 + index / 120 * 0.012)
                for index in iterations
            ]

        figure = go.Figure()
        figure.add_trace(
            go.Scatter(
                x=iterations[:progress],
                y=residual,
                mode="lines",
                name="Residual norm",
                line={"color": "#67d8ea", "width": 2},
            )
        )
        figure.add_trace(
            go.Scatter(
                x=iterations[:progress],
                y=damping,
                mode="lines",
                name="Flutter damping",
                yaxis="y2",
                line={"color": "#78dda8", "width": 2},
            )
        )
        figure.update_layout(
            template="plotly_dark",
            height=230,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin={"l": 44, "r": 44, "t": 18, "b": 36},
            showlegend=True,
            legend={"orientation": "h", "y": 1.12},
            xaxis={"title": "Iteration"},
            yaxis={"title": "Residual"},
            yaxis2={"title": "Damping", "overlaying": "y", "side": "right"},
        )
        return figure

    @app.callback(
        Output("dt-market-stream-chart", "figure"),
        Input("dt-market-history-tick", "n_intervals"),
        State("digital-thread-store", "data"),
    )
    def market_stream_chart(n_intervals, state):
        state = state or initial_state()
        fin = state.get("step4_fin", {})
        progress = 180
        iterations = list(range(1, progress + 1))
        p10 = [185e6 + index * 1.2e6 for index in iterations]
        p50 = [412e6 + index * 0.8e6 for index in iterations]
        p90 = [690e6 + index * 0.5e6 for index in iterations]

        if fin:
            p10[-1] = fin["p10_npv_usd"]
            p50[-1] = fin.get("mean_npv_usd", p50[-1])
            p90[-1] = fin["p90_npv_usd"]

        figure = go.Figure()
        figure.add_trace(
            go.Scatter(
                x=iterations,
                y=[v / 1e6 for v in p10],
                mode="lines",
                name="P10",
                line={"color": "#ffb86b"},
            )
        )
        figure.add_trace(
            go.Scatter(
                x=iterations,
                y=[v / 1e6 for v in p50],
                mode="lines",
                name="P50 / mean",
                line={"color": "#67d8ea"},
            )
        )
        figure.add_trace(
            go.Scatter(
                x=iterations,
                y=[v / 1e6 for v in p90],
                mode="lines",
                name="P90",
                line={"color": "#78dda8"},
            )
        )
        figure.update_layout(
            template="plotly_dark",
            height=300,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin={"l": 52, "r": 24, "t": 48, "b": 42},
            showlegend=True,
            legend={"orientation": "h", "y": 1.14, "x": 0, "xanchor": "left"},
            xaxis={"title": "Convergence iteration", "range": [0, 180]},
            yaxis={
                "title": "NPV (USD millions)",
                "rangemode": "tozero",
                "tickformat": "~s",
                "exponentformat": "SI",
            },
        )
        return figure

    @app.callback(
        Output("digital-thread-store", "data"),
        Output("dt-stale-banner", "children"),
        Output("dt-stale-banner", "className"),
        Input("dt-span", "value"),
        Input("dt-aspect-ratio", "value"),
        Input("dt-sweep", "value"),
        Input("dt-taper", "value"),
        Input("dt-hinge", "value"),
        Input("dt-material", "value"),
        Input("dt-fold-angle", "value"),
        State("digital-thread-store", "data"),
        prevent_initial_call=True,
    )
    def update_geometry(
        span,
        aspect_ratio,
        sweep,
        taper,
        hinge,
        material,
        fold_angle,
        state,
    ):
        state = state or initial_state()
        payload = {
            "span_m": span,
            "aspect_ratio": aspect_ratio,
            "sweep_deg": sweep,
            "taper_ratio": taper,
            "fold_hinge_eta": hinge,
            "material": material,
            "fold_angle_deg": fold_angle,
        }
        prior_hash = state["metadata"]["hashes"]["step1"]
        hash_value = payload_hash(payload)
        state["step1_cad"] = calculate_step1(payload)
        state["metadata"]["hashes"]["step1"] = hash_value
        changed = prior_hash is not None and prior_hash != hash_value
        if changed:
            for key in ("step2", "step3", "step4", "step5"):
                state["metadata"]["stale_flags"][key] = True

        banner = stale_banner(state) if changed else ""
        return state, banner, "dt-stale-banner dt-stale-visible" if changed else "dt-stale-banner"

    @app.callback(
        Output("dt-wing-mesh", "figure"),
        Output("dt-cad-metrics", "children"),
        Output("dt-chord-chart", "figure"),
        Input("digital-thread-store", "data"),
    )
    def geometry_outputs(state):
        cad = state.get("step1_cad", {})
        span = cad.get("span_m", 46.0)
        ar = cad.get("aspect_ratio", 19.5)
        sweep = cad.get("sweep_deg", 24.0)
        taper = cad.get("taper_ratio", 0.35)
        hinge = cad.get("fold_hinge_eta", 0.82)
        mesh = wing_mesh(span, ar, sweep, taper, hinge)

        figure = go.Figure(
            data=[
                go.Mesh3d(
                    x=mesh["x"],
                    y=mesh["y"],
                    z=mesh["z"],
                    i=mesh["i"],
                    j=mesh["j"],
                    k=mesh["k"],
                    intensity=mesh["intensity"],
                    colorscale="Cividis",
                    flatshading=True,
                    showscale=True,
                    colorbar={"title": "Von Mises"},
                    name="Wing OML",
                )
            ]
        )
        figure.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin={"l": 0, "r": 0, "t": 0, "b": 0},
            scene={
                "xaxis": {"title": "Chord"},
                "yaxis": {"title": "Span"},
                "zaxis": {"title": "Thickness"},
                "camera": {"eye": {"x": 1.4, "y": 1.3, "z": 0.9}},
                "aspectmode": "cube",
            },
        )

        lateral, chords, moment, stress = chord_bending_profiles(span, ar, taper)
        chord_chart = go.Figure()
        chord_chart.add_trace(go.Bar(x=lateral, y=chords, name="Chord"))
        chord_chart.add_trace(go.Scatter(x=lateral, y=moment, name="Bending moment", yaxis="y2"))
        chord_chart.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            barmode="group",
            margin={"l": 42, "r": 42, "t": 20, "b": 36},
            yaxis={"title": "Chord (m)"},
            yaxis2={"title": "Moment (kN-m)", "overlaying": "y", "side": "right"},
        )

        metrics = [
            metric_card(f"{cad.get('folded_span_m', 35.4):.1f} m", "Folded span"),
            metric_card(f"{cad.get('wing_mass_kg', 9420):,.0f} kg", "Wing mass"),
            metric_card(cad.get("icao_gate_code", "Code C"), "Gate class"),
            metric_card(f"{cad.get('ref_area_m2', 108.5):.1f} m²", "Reference area"),
        ]
        return figure, metrics, chord_chart

    @app.callback(
        Output("digital-thread-store", "data"),
        Output("dt-solver-status", "children"),
        Output("dt-solver-history-tick", "disabled"),
        Input("dt-run-solver", "n_clicks"),
        State("dt-mach", "value"),
        State("dt-altitude", "value"),
        State("dt-alpha", "value"),
        State("dt-roughness", "value"),
        State("dt-gla", "value"),
        State("digital-thread-store", "data"),
        prevent_initial_call=True,
    )
    def run_solver(n_clicks, mach, altitude, alpha, roughness, gla, state):
        state = state or initial_state()
        cad = state["step1_cad"] or calculate_step1(initial_geometry())
        payload = simulation_results(
            mach,
            altitude,
            roughness,
            gla,
            cad["span_m"],
            cad["aspect_ratio"],
        )
        payload.update(
            {
                "alpha_deg": alpha,
                "roughness_pct": roughness,
                "gla_mode": gla,
                "mach": mach,
                "altitude_ft": altitude,
            }
        )
        state["step2_sim"] = payload
        hash_value = payload_hash(payload)
        state["metadata"]["hashes"]["step2"] = hash_value
        state["metadata"]["stale_flags"]["step2"] = False
        state["metadata"]["stale_flags"]["step3"] = True
        state["metadata"]["stale_flags"]["step4"] = True
        state["metadata"]["stale_flags"]["step5"] = True
        return state, "Solver complete — 625 operating points evaluated", True

    @app.callback(
        Output("dt-solver-stream", "url"),
        Input("dt-mach", "value"),
        Input("dt-run-solver", "n_clicks"),
    )
    def solver_url(mach, n_clicks):
        return f"/stream/aero-solver?mach={mach or 0.79}&iterations=120"

    @app.callback(
        Output("dt-solver-metrics", "children"),
        Output("dt-drag-polar", "figure"),
        Output("dt-flutter-map", "figure"),
        Input("digital-thread-store", "data"),
    )
    def simulation_outputs(state):
        sim = state.get("step2_sim", {})
        if not sim:
            sim = {
                "cruise_ld_clean": 24.8,
                "cruise_ld_operational": 22.9,
                "max_operating_mach_mmo": 0.82,
                "flutter_margin_pct": 18.4,
            }
        clean_ld = sim.get("cruise_ld_clean", 24.8)
        operational_ld = sim.get("cruise_ld_operational", 22.9)
        flutter = sim.get("flutter_margin_pct", 18.4)

        metrics = [
            metric_card(f"{clean_ld:.1f}", "Clean L/D"),
            metric_card(f"{operational_ld:.1f}", "Operational L/D"),
            metric_card(f"{flutter:.1f}% ", "Flutter margin"),
            metric_card(f"{sim.get('max_operating_mach_mmo', 0.82):.3f}", "M_MO"),
        ]

        cls = [0.3, 0.45, 0.60, 0.75, 0.90, 1.05]
        clean_cd = [0.012 + cl**2 / (18 * 3.14) for cl in cls]
        operational_cd = [value * 1.08 for value in clean_cd]
        polar = go.Figure()
        polar.add_trace(
            go.Scatter(
                x=clean_cd,
                y=cls,
                mode="lines+markers",
                name="Clean",
                line={"color": "#67d8ea", "width": 3},
                marker={"color": "#67d8ea", "size": 8},
                hovertemplate="C_D %{x:.4f}<br>C_L %{y:.2f}<extra>Clean</extra>",
            )
        )
        polar.add_trace(
            go.Scatter(
                x=operational_cd,
                y=cls,
                mode="lines+markers",
                name="Contaminated",
                line={"color": "#78dda8", "width": 3, "dash": "dash"},
                marker={"color": "#78dda8", "size": 8},
                hovertemplate="C_D %{x:.4f}<br>C_L %{y:.2f}<extra>Contaminated</extra>",
            )
        )
        polar.update_layout(
            template="plotly_dark",
            height=360,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font={"color": "#edf5ff", "family": "Manrope, sans-serif"},
            margin={"l": 44, "r": 18, "t": 20, "b": 36},
            showlegend=True,
            legend={"orientation": "h", "y": 1.12},
            xaxis={
                "title": "Drag coefficient C_D",
                "range": [0.0, 0.055],
                "gridcolor": "rgba(155,178,211,.14)",
                "zerolinecolor": "rgba(155,178,211,.25)",
                "color": "#edf5ff",
            },
            yaxis={
                "title": "Lift coefficient C_L",
                "range": [0.25, 1.12],
                "gridcolor": "rgba(155,178,211,.14)",
                "zerolinecolor": "rgba(155,178,211,.25)",
                "color": "#edf5ff",
            },
        )

        machs = [0.72, 0.76, 0.79, 0.82, 0.86]
        speeds = [180, 200, 220, 240, 260]
        z = []
        for speed in speeds:
            z.append(
                [
                    max(-12.0, flutter - abs(speed - 220) * 0.08 - abs(mach - 0.79) * 55)
                    for mach in machs
                ]
            )
        flutter_map = go.Figure(
            data=go.Heatmap(
                x=machs,
                y=speeds,
                z=z,
                colorscale="RdYlGn",
                zmid=15,
                name="Damping %",
            )
        )
        flutter_map.update_layout(
            template="plotly_dark",
            height=360,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font={"color": "#edf5ff", "family": "Manrope, sans-serif"},
            margin={"l": 48, "r": 18, "t": 20, "b": 38},
            xaxis={
                "title": "Mach",
                "gridcolor": "rgba(155,178,211,.14)",
                "color": "#edf5ff",
            },
            yaxis={
                "title": "Equivalent airspeed (kt)",
                "range": [175, 265],
                "gridcolor": "rgba(155,178,211,.14)",
                "color": "#edf5ff",
            },
            coloraxis={
                "colorbar": {
                    "title": {
                        "text": "Damping %",
                        "font": {"color": "#edf5ff"},
                    },
                    "tickfont": {"color": "#edf5ff"},
                }
            },
        )
        return metrics, polar, flutter_map

    @app.callback(
        Output("digital-thread-store", "data"),
        Output("dt-route-summary", "children"),
        Output("dt-route-map", "figure"),
        Input("dt-origin", "value"),
        Input("dt-destination", "value"),
        Input("dt-waypoint", "value"),
        Input("dt-weather-layers", "value"),
        State("digital-thread-store", "data"),
    )
    def update_route(origin, destination, waypoint, layers, state):
        state = state or initial_state()
        cad = state["step1_cad"] or calculate_step1(initial_geometry())
        sim = state["step2_sim"] or {}
        operational_ld = sim.get("cruise_ld_operational", 22.9)
        route = route_result(
            origin,
            destination,
            cad["icao_gate_code"],
            operational_ld,
            sim.get("fuel_flow_lookup_id", "polar-grid"),
            waypoint,
            AIRPORTS,
        )
        state["step3_gis"] = route
        hash_value = payload_hash(route)
        state["metadata"]["hashes"]["step3"] = hash_value
        state["metadata"]["stale_flags"]["step3"] = False
        state["metadata"]["stale_flags"]["step4"] = True
        state["metadata"]["stale_flags"]["step5"] = True

        summary = [
            metric_card(f"{route['distance_km']:,.0f} km", "Great-circle distance"),
            metric_card(f"{route['block_fuel_kg']:,.0f} kg", "Block fuel"),
            metric_card(f"{route['block_time_hrs']:.2f} h", "Block time"),
            metric_card(f"{route['co2_saved_tonnes_per_flight']:.1f} t", "CO₂ saved / flight"),
        ]

        origin_airport = AIRPORTS[origin]
        destination_airport = AIRPORTS[destination]
        route_figure = go.Figure()
        route_figure.add_trace(
            go.Scattergeo(
                lon=[origin_airport["lon"], destination_airport["lon"]],
                lat=[origin_airport["lat"], destination_airport["lat"]],
                mode="lines+markers",
                line={"width": 4, "color": "#67d8ea"},
                marker={
                    "size": [18, 18],
                    "color": ["#67d8ea", "#78dda8"],
                    "line": {"color": "#edf5ff", "width": 1.5},
                },
                name="Mission route",
                text=[origin_airport["name"], destination_airport["name"]],
                hovertemplate="<b>%{text}</b><extra>Airport</extra>",
            )
        )
        route_figure.add_trace(
            go.Scattergeo(
                lon=[airport["lon"] for airport in AIRPORTS.values()],
                lat=[airport["lat"] for airport in AIRPORTS.values()],
                mode="markers",
                marker={
                    "size": 7,
                    "color": "#9bb3ce",
                    "opacity": 0.75,
                    "line": {"color": "#edf5ff", "width": 0.5},
                },
                text=[airport["name"] for airport in AIRPORTS.values()],
                hovertemplate="<b>%{text}</b><extra>Network airport</extra>",
                name="Airport network",
            )
        )
        if waypoint and waypoint in AIRPORTS:
            wp = AIRPORTS[waypoint]
            route_figure.add_trace(
                go.Scattergeo(
                    lon=[origin_airport["lon"], wp["lon"], destination_airport["lon"]],
                    lat=[origin_airport["lat"], wp["lat"], destination_airport["lat"]],
                    mode="lines+markers",
                    line={"width": 2, "dash": "dot", "color": "#ffb86b"},
                    name="Waypoint reroute",
                )
            )
        if "CAT" in (layers or []):
            cat = route_cat_polygon(origin, destination, waypoint)
            route_figure.add_trace(
                go.Scattergeo(
                    lon=cat["lon"],
                    lat=cat["lat"],
                    fill="toself",
                    fillcolor="rgba(255,92,92,.22)",
                    line={"color": "#ff6b6b"},
                    name="CAT polygon",
                    hovertemplate=(
                        "<b>CAT corridor</b><br>"
                        "Route-relative hazard zone<extra></extra>"
                    ),
                )
            )
        if "JET" in (layers or []):
            route_figure.add_trace(
                go.Scattergeo(
                    lon=[-130, -90, -35, 20, 75, 135],
                    lat=[38, 42, 46, 49, 44, 38],
                    mode="lines+markers",
                    line={"width": 2, "color": "#72b8ff", "dash": "dash"},
                    marker={"size": 5, "symbol": "arrow-bar-up", "color": "#72b8ff"},
                    name="250 hPa jet stream",
                )
            )
        if "GATE" in (layers or []):
            gate_airports = (origin, destination)
            route_figure.add_trace(
                go.Scattergeo(
                    lon=[AIRPORTS[code]["lon"] for code in gate_airports],
                    lat=[AIRPORTS[code]["lat"] for code in gate_airports],
                    mode="markers",
                    marker={
                        "size": 28,
                        "symbol": "circle-open",
                        "color": "#78dda8",
                        "line": {"width": 2},
                    },
                    text=[f"{code} gate compatible" for code in gate_airports],
                    hovertemplate="<b>%{text}</b><extra>ICAO gate</extra>",
                    name="ICAO gate compatibility",
                )
            )
        route_figure.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin={"l": 0, "r": 0, "t": 0, "b": 0},
            geo={
                "projection": {"type": "natural earth"},
                "showland": True,
                "landcolor": "#132238",
                "oceancolor": "#07101f",
                "countrycolor": "#2a3a51",
                "showcoastlines": True,
                "showcountries": True,
                "showlakes": True,
                "lakecolor": "#07101f",
                "showrivers": False,
                "bgcolor": "rgba(7,16,31,0)",
                "fitbounds": "locations",
            },
            legend={"bgcolor": "rgba(7,16,31,.75)", "font": {"color": "#edf5ff"}},
        )
        return state, summary, route_figure

    if HAS_OPENLAYERS:
        @app.callback(
            Output("dt-route-vector", "data"),
            Output("dt-route-line", "data"),
            Output("dt-route-hazards", "data"),
            Output("dt-openlayers-map", "center"),
            Output("dt-openlayers-map", "zoom"),
            Input("dt-origin", "value"),
            Input("dt-destination", "value"),
            Input("dt-waypoint", "value"),
            Input("dt-weather-layers", "value"),
        )
        def update_openlayers_route(origin, destination, waypoint, layers):
            origin_airport = AIRPORTS[origin]
            destination_airport = AIRPORTS[destination]
            center = [
                (origin_airport["lon"] + destination_airport["lon"]) / 2,
                (origin_airport["lat"] + destination_airport["lat"]) / 2,
            ]
            distance_lon = abs(origin_airport["lon"] - destination_airport["lon"])
            zoom = 3 if distance_lon > 80 else 4
            return (
                route_points_geojson(origin, destination, waypoint),
                route_line_geojson(origin, destination, waypoint),
                route_hazard_geojson(layers, origin, destination, waypoint),
                center,
                zoom,
            )

    if HAS_ECHARTSX:
        @app.callback(
            Output("dt-route-echarts", "option"),
            Input("dt-origin", "value"),
            Input("dt-destination", "value"),
            Input("dt-weather-layers", "value"),
        )
        def update_route_echarts(origin, destination, layers):
            option = route_echarts_option()
            option["title"]["text"] = f"{origin}–{destination} mission profile"
            return option

    @app.callback(
        Output("digital-thread-store", "data"),
        Output("dt-finance-metrics", "children"),
        Output("dt-waterfall", "figure"),
        Output("dt-npv-distribution", "figure"),
        Output("dt-market-history-tick", "disabled"),
        Input("dt-run-finance", "n_clicks"),
        State("dt-fleet-size", "value"),
        State("dt-capex-premium", "value"),
        State("dt-wacc", "value"),
        State("dt-fuel-range", "value"),
        State("dt-carbon-range", "value"),
        State("digital-thread-store", "data"),
    )
    def run_finance(
        n_clicks,
        fleet_size,
        capex,
        wacc,
        fuel_range,
        carbon_range,
        state,
    ):
        state = state or initial_state()
        route = state["step3_gis"] or {}
        custom_cost = sum(
            float(row.get("amount", 0)) for row in state.get("custom_cost_lines", [])
        )
        fin = monte_carlo(
            fleet_size,
            capex,
            wacc,
            fuel_range[0],
            fuel_range[1],
            carbon_range[0],
            carbon_range[1],
            route.get("baseline_fuel_delta_pct", -14.2),
            route.get("co2_saved_tonnes_per_flight", 19.8),
            route.get("gate_penalty_usd_per_turn", 0),
            custom_cost,
        )
        state["step4_fin"] = fin
        state["metadata"]["hashes"]["step4"] = payload_hash(fin)
        state["metadata"]["stale_flags"]["step4"] = False
        state["metadata"]["stale_flags"]["step5"] = True

        metrics = [
            metric_card(f"${fin['mean_npv_usd']/1e6:.1f}M", "Mean NPV"),
            metric_card(f"${fin['p10_npv_usd']/1e6:.1f}M", "P10 NPV"),
            metric_card(f"${fin['p90_npv_usd']/1e6:.1f}M", "P90 NPV"),
            metric_card(f"{fin['irr_pct']:.1f}% ", "IRR"),
            metric_card(f"${fin['p50_npv_usd']/1e6:.1f}M", "P50 NPV"),
            metric_card(
                f"${fin['breakeven_jet_fuel_usd_gal']:.2f}/gal",
                "Breakeven fuel",
            ),
            metric_card(f"{fin['payback_years']:.1f} yrs", "Payback"),
        ]

        waterfall = go.Figure(
            go.Waterfall(
                x=[
                    "CAPEX",
                    "Fuel savings",
                    "Carbon credits",
                    "Maintenance",
                    "Gate costs",
                    "Fleet NPV",
                ],
                y=[
                    -capex * fleet_size,
                    0.65e9,
                    0.25e9,
                    -0.18e9,
                    -route.get("gate_penalty_usd_per_turn", 0) * 620,
                    fin["mean_npv_usd"],
                ],
                measure=["relative", "relative", "relative", "relative", "relative", "total"],
                increasing={"marker": {"color": "#67d8ea"}},
                decreasing={"marker": {"color": "#ff8a8a"}},
                totals={"marker": {"color": "#78dda8"}},
            )
        )
        waterfall.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin={"l": 44, "r": 18, "t": 20, "b": 44},
        )

        npvs = fin["npv_samples"][::20]
        npv_distribution = go.Figure(
            go.Histogram(
                x=[value / 1e6 for value in npvs],
                nbinsx=32,
                marker={"color": "#67d8ea", "line": {"color": "#a8eff7", "width": 1}},
            )
        )
        npv_distribution.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin={"l": 44, "r": 18, "t": 20, "b": 38},
            xaxis={"title": "Fleet NPV (USD millions)"},
            yaxis={"title": "Monte Carlo paths"},
        )
        return state, metrics, waterfall, npv_distribution, True

    @app.callback(
        Output("dt-snapshot-store", "data"),
        Output("dt-snapshot-status", "children"),
        Input("dt-save-snapshot", "n_clicks"),
        State("dt-snapshot-name", "value"),
        State("digital-thread-store", "data"),
        State("dt-snapshot-store", "data"),
    )
    def save_snapshot(n_clicks, name, state, snapshots):
        snapshots = snapshots or []
        state = state or initial_state()
        if len(snapshots) >= 4:
            return snapshots, "Maximum of 4 candidates loaded"
        candidate = {
            "name": name or f"Candidate {len(snapshots)+1}",
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S UTC"),
            "state": state,
        }
        snapshots.append(candidate)
        return snapshots, f"{candidate['name']} saved"

    @app.callback(
        Output("dt-radar-chart", "figure"),
        Output("dt-comparison-table", "children"),
        Output("dt-lineage-chart", "figure"),
        Input("dt-snapshot-store", "data"),
    )
    def audit_outputs(snapshots):
        snapshots = snapshots or []
        radar = go.Figure()
        table_rows = []
        categories = [
            "Structural efficiency",
            "Operational L/D",
            "Flutter safety",
            "Gate compatibility",
            "Risk-adjusted NPV",
        ]
        for snapshot in snapshots:
            state = snapshot["state"]
            cad = state.get("step1_cad", {})
            sim = state.get("step2_sim", {})
            fin = state.get("step4_fin", {})
            gate_score = 100 if cad.get("icao_gate_code") == "Code C" else 55
            values = [
                max(0, 100 - cad.get("wing_mass_kg", 10000) / 140),
                min(100, sim.get("cruise_ld_operational", 22) * 4),
                min(100, sim.get("flutter_margin_pct", 18) * 4),
                gate_score,
                min(100, max(0, fin.get("p10_npv_usd", 0) / 1e6)),
            ]
            radar.add_trace(
                go.Scatterpolar(
                    r=values + [values[0]],
                    theta=categories + [categories[0]],
                    fill="toself",
                    name=snapshot["name"],
                )
            )
            table_rows.append(
                html.Tr(
                    [
                        html.Td(snapshot["name"]),
                        html.Td(f"{cad.get('wing_mass_kg', 0):,.0f} kg"),
                        html.Td(f"{sim.get('cruise_ld_operational', 0):.1f}"),
                        html.Td(f"{sim.get('flutter_margin_pct', 0):.1f}%"),
                        html.Td(cad.get("icao_gate_code", "Pending")),
                        html.Td(f"${fin.get('mean_npv_usd', 0)/1e6:.1f}M"),
                    ]
                )
            )
        radar.update_layout(
            template="plotly_dark",
            polar={"radialaxis": {"visible": True, "range": [0, 100]}},
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin={"l": 40, "r": 40, "t": 20, "b": 20},
        )
        table = html.Table(
            [
                html.Thead(
                    html.Tr(
                        [
                            html.Th("Candidate"),
                            html.Th("Wing mass"),
                            html.Th("Operational L/D"),
                            html.Th("Flutter"),
                            html.Th("Gate"),
                            html.Th("Mean NPV"),
                        ]
                    )
                ),
                html.Tbody(table_rows),
            ],
            className="dt-table",
        )

        lineage = go.Figure()
        labels = ["Geometry", "Aerodynamics", "Route", "Fleet finance", "Audit"]
        lineage.add_trace(
            go.Sankey(
                node={
                    "label": labels,
                    "color": ["#67d8ea", "#78dda8", "#ffb86b", "#c09cff", "#edf5ff"],
                },
                link={
                    "source": [0, 1, 2, 3],
                    "target": [1, 2, 3, 4],
                    "value": [1, 1, 1, 1],
                },
            )
        )
        lineage.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin={"l": 20, "r": 20, "t": 20, "b": 20},
        )
        return radar, table, lineage

    @app.callback(
        Output("dt-download", "data"),
        Output("dt-snapshot-status", "children"),
        Input("dt-export-dossier", "n_clicks"),
        State("digital-thread-store", "data"),
        State("dt-snapshot-store", "data"),
        State("dt-lead-notes", "value"),
        State("dt-signoff-gates", "value"),
        prevent_initial_call=True,
    )
    def export_dossier(n_clicks, state, snapshots, notes, gates):
        state = state or initial_state()
        stale = [
            flag
            for flag, value in state["metadata"]["stale_flags"].items()
            if value
        ]
        required_gates = {"flutter", "gate", "p10"}
        gates = set(gates or [])
        if stale:
            return no_update, "Export blocked: downstream state is stale"
        if required_gates - gates:
            missing = ", ".join(sorted(required_gates - gates))
            return no_update, f"Export blocked: sign-off gates missing: {missing}"
        report = {
            "project": "Aero-FinTech Digital Thread",
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S UTC"),
            "lead_engineer_notes": notes or "",
            "digital_thread": state,
            "snapshots": snapshots,
        }
        return (
            dcc.send_string(
                json.dumps(report, indent=2),
                "aero_fintech_digital_thread.json",
            ),
            "Digital-thread dossier exported",
        )

    @app.callback(
        Output("dt-upload-status", "children"),
        Output("digital-thread-store", "data"),
        Input("dt-cad-upload", "contents"),
        State("dt-cad-upload", "filename"),
        State("digital-thread-store", "data"),
    )
    def upload_cad(contents, filename, state):
        state = state or initial_state()
        if contents is None:
            return "No CAD or airfoil file loaded", state
        allowed = {".step", ".stl", ".iges", ".json", ".dat"}
        suffix = ("." + filename.rsplit(".", 1)[-1].lower()) if filename and "." in filename else ""
        if suffix not in allowed:
            return "Unsupported CAD format. Use STEP, STL, IGES, JSON, or DAT.", state
        try:
            payload = contents.split(",", 1)[1]
            import base64
            decoded = base64.b64decode(payload)
        except (IndexError, ValueError, TypeError):
            return "Upload could not be decoded", state
        if len(decoded) > 5 * 1024 * 1024:
            return "Upload exceeds the 5 MB prototype limit", state
        cad = state["step1_cad"] or calculate_step1(initial_geometry())
        cad["mesh_asset_id"] = f"upload-{payload_hash({'filename': filename})[:12]}"
        cad["uploaded_filename"] = filename
        cad["uploaded_bytes"] = len(decoded)
        cad["ingestion_status"] = "metadata-linked"
        state["step1_cad"] = cad
        state["metadata"]["stale_flags"]["step2"] = True
        state["metadata"]["stale_flags"]["step3"] = True
        state["metadata"]["stale_flags"]["step4"] = True
        state["metadata"]["stale_flags"]["step5"] = True
        return f"{filename} uploaded and linked to the digital thread", state

    @app.callback(
        Output("dt-custom-cost-list", "children"),
        Output("dt-custom-cost-store", "data"),
        Output("digital-thread-store", "data"),
        Input("dt-add-cost", "n_clicks"),
        State("dt-cost-name", "value"),
        State("dt-cost-amount", "value"),
        State("dt-custom-cost-store", "data"),
        State("digital-thread-store", "data"),
    )
    def add_custom_cost(n_clicks, name, amount, cost_store, state):
        cost_store = cost_store or []
        state = state or initial_state()
        if n_clicks and name:
            cost_store.append({"name": name, "amount": float(amount or 0)})
            state["custom_cost_lines"] = cost_store
            state["metadata"]["stale_flags"]["step4"] = True
            state["metadata"]["stale_flags"]["step5"] = True
        rows = [
            html.Div(
                [
                    html.Span(row["name"], className="dt-cost-name"),
                    html.Strong(f"${row['amount']:,.0f}", className="dt-cost-value"),
                ],
                className="dt-cost-row",
            )
            for row in cost_store
        ]
        return rows or [html.Div("No custom cost lines", className="dt-muted")], cost_store, state


def initial_geometry() -> dict:
    return {
        "span_m": 46.0,
        "aspect_ratio": 19.5,
        "sweep_deg": 24.0,
        "taper_ratio": 0.35,
        "fold_hinge_eta": 0.82,
        "material": "CFRP Composite",
        "fold_angle_deg": 0,
    }


def calculate_step1(payload: dict) -> dict:
    results = wing_results(
        payload["span_m"],
        payload["aspect_ratio"],
        payload["sweep_deg"],
        payload["taper_ratio"],
        payload["fold_hinge_eta"],
        payload["material"],
    )
    return {
        **payload,
        **results,
        "mesh_asset_id": "cad_synthetic_8841",
    }


def initial_state() -> dict:
    cad = calculate_step1(initial_geometry())
    state = {
        "metadata": {
            "session_id": "standalone-session",
            "active_step": 1,
            "hashes": {"step1": None, "step2": None, "step3": None, "step4": None},
            "stale_flags": {
                "step2": False,
                "step3": False,
                "step4": False,
                "step5": False,
            },
        },
        "step1_cad": cad,
        "step2_sim": {},
        "step3_gis": {},
        "step4_fin": {},
        "snapshots": [],
        "custom_cost_lines": [],
    }
    state["metadata"]["hashes"]["step1"] = payload_hash(initial_geometry())
    return state


def stale_banner(state: dict) -> str:
    stale = [
        step
        for step, value in state["metadata"]["stale_flags"].items()
        if value
    ]
    if not stale:
        return ""
    labels = {
        "step2": "Aerodynamics",
        "step3": "Route logistics",
        "step4": "Fleet economics",
        "step5": "Executive audit",
    }
    return "Upstream parameters modified — re-validate " + ", ".join(
        labels[key] for key in stale
    )

def route_points_geojson(
    origin: str,
    destination: str,
    waypoint: str | None,
):
    features = []
    for code in (origin, destination, waypoint):
        if code and code in AIRPORTS:
            airport = AIRPORTS[code]
            features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [airport["lon"], airport["lat"]],
                    },
                    "properties": {
                        "name": airport["name"],
                        "code": code,
                        "active": code in (origin, destination),
                    },
                }
            )
    return {"type": "FeatureCollection", "features": features}


def route_line_geojson(
    origin: str,
    destination: str,
    waypoint: str | None,
):
    coordinates = []
    for code in (origin, waypoint, destination):
        if code and code in AIRPORTS:
            airport = AIRPORTS[code]
            coordinates.append([airport["lon"], airport["lat"]])
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": coordinates},
                "properties": {"name": "Mission route", "kind": "route"},
            }
        ],
    }


def route_cat_polygon(
    origin: str,
    destination: str,
    waypoint: str | None = None,
) -> dict:
    codes = [origin, waypoint, destination]
    points = [AIRPORTS[code] for code in codes if code and code in AIRPORTS]
    if not points:
        return {"lon": [35, 45, 55, 45], "lat": [35, 42, 38, 31]}

    center_lon = sum(point["lon"] for point in points) / len(points)
    center_lat = sum(point["lat"] for point in points) / len(points)
    span_lon = max(4.0, min(16.0, abs(origin_destination_lon_delta(origin, destination)) * 0.12))
    span_lat = max(3.0, min(10.0, abs(origin_destination_lat_delta(origin, destination)) * 0.18))

    lon = [
        center_lon - span_lon,
        center_lon - span_lon * 0.25,
        center_lon + span_lon,
        center_lon + span_lon * 0.25,
    ]
    lat = [
        center_lat - span_lat * 0.45,
        center_lat + span_lat,
        center_lat + span_lat * 0.35,
        center_lat - span_lat,
    ]
    return {"lon": lon + [lon[0]], "lat": lat + [lat[0]]}


def origin_destination_lon_delta(origin: str, destination: str) -> float:
    return AIRPORTS[destination]["lon"] - AIRPORTS[origin]["lon"]


def origin_destination_lat_delta(origin: str, destination: str) -> float:
    return AIRPORTS[destination]["lat"] - AIRPORTS[origin]["lat"]


def route_hazard_geojson(
    layers: list[str] | None,
    origin: str = "BOM",
    destination: str = "LHR",
    waypoint: str | None = None,
):
    features = []
    if "CAT" in (layers or []):
        cat = route_cat_polygon(origin, destination, waypoint)
        ring = [
            [lon, lat]
            for lon, lat in zip(cat["lon"], cat["lat"])
        ]
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [ring],
                },
                "properties": {"name": "CAT polygon", "type": "hazard"},
            }
        )
    return {"type": "FeatureCollection", "features": features}


def route_echarts_option() -> dict:
    return {
        "title": {"text": "Mission profile", "left": 12, "top": 8},
        "tooltip": {"trigger": "axis"},
        "legend": {"top": 8, "textStyle": {"color": "#edf5ff"}},
        "textStyle": {"color": "#edf5ff"},
        "grid": {"left": 48, "right": 20, "top": 52, "bottom": 36},
        "xAxis": {
            "type": "category",
            "name": "Distance",
            "data": ["0", "25%", "50%", "75%", "100%"],
        },
        "yAxis": [
            {"type": "value", "name": "Altitude", "position": "left"},
            {"type": "value", "name": "Fuel", "position": "right"},
        ],
        "series": [
            {
                "name": "Altitude",
                "type": "line",
                "data": [12000, 37000, 39000, 36000, 0],
                "smooth": True,
                "symbol": "none",
            },
            {
                "name": "Remaining fuel",
                "type": "line",
                "yAxisIndex": 1,
                "data": [38450, 30000, 21800, 11200, 0],
                "smooth": True,
                "symbol": "none",
            },
        ],
    }


def page_header(index: str, eyebrow: str, title: str, description: str) -> html.Header:
    return html.Header(
        className="dt-page-header",
        children=[
            html.Div(
                [
                    html.Span(index, className="dt-page-index"),
                    html.Span(eyebrow, className="dt-kicker"),
                ],
                className="dt-page-meta",
            ),
            html.Div(
                [
                    html.H1(title, className="dt-title"),
                    html.P(description, className="dt-description"),
                ]
            ),
        ],
    )


def workflow_controls(current: str) -> html.Div:
    names = [item[0] for item in PAGES]
    index = names.index(current)
    controls = []
    if index > 0:
        previous = names[index - 1]
        controls.append(
            dcc.Link(
                "Back",
                href="/" if previous == "geometry" else f"/{previous}",
                className="dt-btn dt-btn-secondary",
            )
        )
    if index + 1 < len(names):
        following = names[index + 1]
        controls.append(
            dcc.Link(
                "Continue",
                href=f"/{following}",
                className="dt-btn dt-btn-primary",
            )
        )
    return html.Div(controls, className="dt-workflow-controls")


def metric_card(value: str, label: str) -> html.Div:
    return html.Div(
        [
            html.Div(value, className="dt-metric-value"),
            html.Div(label, className="dt-metric-label"),
        ],
        className="dt-metric-card",
    )


def geometry_page() -> html.Section:
    return html.Section(
        className="dt-page-inner",
        children=[
            page_header(
                "01",
                "PARAMETRIC CAD",
                "Morphing wing geometry",
                "Define the outer mold line, spar strategy, folding hinge, "
                "and airport gate envelope.",
            ),
            html.Div(
                className="dt-geometry-layout",
                children=[
                    html.Div(
                        className="dt-control-panel",
                        children=[
                            html.Div("DESIGN VARIABLES", className="dt-kicker"),
                            control_slider("dt-span", "Wingspan", 32, 52, 46, 1, " m"),
                            control_slider(
                                "dt-aspect-ratio",
                                "Aspect ratio",
                                12,
                                24,
                                19.5,
                                0.5,
                                "",
                            ),
                            control_slider("dt-sweep", "Quarter-chord sweep", 15, 35, 24, 1, "°"),
                            control_slider("dt-taper", "Taper ratio", 0.20, 0.50, 0.35, 0.01, ""),
                            control_slider("dt-hinge", "Hinge station", 0.70, 0.90, 0.82, 0.01, ""),
                            html.Label("Primary wingbox material", className="dt-control-label"),
                            dcc.Dropdown(
                                id="dt-material",
                                value="CFRP Composite",
                                clearable=False,
                                options=[
                                    {"label": "CFRP Composite", "value": "CFRP Composite"},
                                    {"label": "Al-Li 2099", "value": "Al-Li 2099"},
                                    {
                                        "label": "Hybrid Titanium-CFRP",
                                        "value": "Hybrid Titanium-CFRP",
                                    },
                                ],
                                className="dt-dropdown",
                            ),
                            html.Label("Fold angle", className="dt-control-label"),
                            dcc.RadioItems(
                                id="dt-fold-angle",
                                value=0,
                                inline=True,
                                options=[
                                    {"label": " 0° Flight", "value": 0},
                                    {"label": " 90° Gate", "value": 90},
                                ],
                                className="dt-radio",
                            ),
                            html.Div(
                                "CAD / AIRFOIL INGESTION",
                                className="dt-kicker dt-section-kicker",
                            ),
                            dcc.Upload(
                                id="dt-cad-upload",
                                children=html.Div(
                                    [
                                        "Drop STEP/STL/IGES/DAT",
                                        html.Br(),
                                        html.Small("or click to browse"),
                                    ]
                                ),
                                multiple=False,
                                className="dt-upload",
                            ),
                            html.Div(id="dt-upload-status", className="dt-upload-status"),
                        ],
                    ),
                    html.Div(
                        className="dt-cad-panel",
                        children=[
                            html.Div(
                                className="dt-panel-head",
                                children=[
                                    html.Div("OUTER MOLD LINE / SPAR VIEW", className="dt-kicker"),
                                    html.Div("3D", className="dt-tag"),
                                ],
                            ),
                            dcc.Graph(
                                id="dt-wing-mesh",
                                config={"responsive": True, "displayModeBar": True},
                                className="dt-cad-graph",
                            ),
                        ],
                    ),
                    html.Aside(
                        className="dt-cad-results",
                        children=[
                            html.Div("STRUCTURAL CHECK", className="dt-kicker"),
                            html.Div(id="dt-cad-metrics", className="dt-metric-stack"),
                            dcc.Graph(
                                id="dt-chord-chart",
                                config={"responsive": True, "displayModeBar": False},
                                className="dt-chord-chart",
                            ),
                        ],
                    ),
                ],
            ),
            workflow_controls("geometry"),
            dcc.Interval(id="dt-clock-tick", interval=1000, n_intervals=0),
        ],
    )


def control_slider(
    id_: str,
    label: str,
    minimum: float,
    maximum: float,
    value: float,
    step: float,
    suffix: str,
) -> html.Div:
    return html.Div(
        [
            html.Label(label, className="dt-control-label"),
            dcc.Slider(
                id=id_,
                min=minimum,
                max=maximum,
                step=step,
                value=value,
                tooltip={"placement": "bottom", "always_visible": True},
                className="dt-slider",
            ),
        ],
        className="dt-control",
    )


def simulation_page() -> html.Section:
    stream = (
        LogStream(
            id="dt-solver-stream",
            url="/stream/aero-solver?mach=0.79&iterations=120",
            format="ndjson",
            max_items=300,
            max_bytes=2 * 1024 * 1024,
            overflow_policy="drop-oldest",
            throttle_ms=500,
            height="220px",
            close_on_done=True,
        )
        if HAS_STREAMS
        else html.Div("Solver stream adapter unavailable", className="dt-unavailable")
    )
    return html.Section(
        className="dt-page-inner",
        children=[
            page_header(
                "02",
                "MULTI-FIDELITY SOLVER",
                "Aerodynamics & aeroelastic stability",
                "Couple compressibility, contamination, gust-load alleviation, "
                "and flutter boundaries.",
            ),
            html.Div(
                className="dt-simulation-layout",
                children=[
                    html.Div(
                        className="dt-control-panel",
                        children=[
                            html.Div("FLIGHT ENVELOPE", className="dt-kicker"),
                            control_slider("dt-mach", "Cruise Mach", 0.72, 0.86, 0.79, 0.01, ""),
                            control_slider(
                                "dt-altitude",
                                "Cruise altitude",
                                28000,
                                43000,
                                37000,
                                500,
                                " ft",
                            ),
                            control_slider(
                                "dt-alpha",
                                "Angle of attack",
                                -2.0,
                                10.0,
                                4.0,
                                0.5,
                                "°",
                            ),
                            control_slider(
                                "dt-roughness",
                                "Insect contamination",
                                0,
                                100,
                                20,
                                5,
                                "%",
                            ),
                            html.Label("Gust-load alleviation", className="dt-control-label"),
                            dcc.RadioItems(
                                id="dt-gla",
                                value="Active Fly-by-Wire",
                                inline=True,
                                options=[
                                    {"label": " Disabled", "value": "Disabled"},
                                    {
                                        "label": " Passive hinge",
                                        "value": "Passive Aeroelastic Hinge",
                                    },
                                    {"label": " Fly-by-wire", "value": "Active Fly-by-Wire"},
                                ],
                                className="dt-radio",
                            ),
                            html.Button(
                                "Run solver batch",
                                id="dt-run-solver",
                                n_clicks=0,
                                className="dt-btn dt-btn-primary",
                            ),
                            html.Div(id="dt-solver-status", className="dt-solver-status"),
                        ],
                    ),
                    html.Div(
                        className="dt-solver-panel",
                        children=[
                            html.Div(
                                className="dt-panel-head",
                                children=[
                                    html.Div("LIVE SOLVER CHANNEL", className="dt-kicker"),
                                    html.Div("25 × 25 sweep", className="dt-tag"),
                                ],
                            ),
                            stream,
                            html.Div(id="dt-solver-metrics", className="dt-metric-grid"),
                            dcc.Graph(
                                id="dt-solver-stream-chart",
                                className="dt-stream-chart",
                                config={"responsive": True, "displayModeBar": False},
                            ),
                            dcc.Interval(
                                id="dt-solver-history-tick",
                                interval=1000,
                                n_intervals=0,
                                disabled=True,
                            ),
                        ],
                    ),
                ],
            ),
            html.Div(
                className="dt-simulation-charts",
                children=[
                    html.Div(
                        [
                            html.Div("DRAG POLAR", className="dt-kicker"),
                            dcc.Graph(id="dt-drag-polar", className="dt-chart"),
                        ],
                        className="dt-chart-panel",
                    ),
                    html.Div(
                        [
                            html.Div("FLUTTER STABILITY", className="dt-kicker"),
                            dcc.Graph(id="dt-flutter-map", className="dt-chart"),
                        ],
                        className="dt-chart-panel",
                    ),
                ],
            ),
            workflow_controls("simulation"),
        ],
    )


def route_page() -> html.Section:
    return html.Section(
        className="dt-page-inner",
        children=[
            page_header(
                "03",
                "GLOBAL NETWORK",
                "Route weather & gate logistics",
                "Build a mission route, reroute around hazards, "
                "and enforce airport infrastructure compatibility.",
            ),
            html.Div(
                className="dt-route-layout",
                children=[
                    html.Aside(
                        className="dt-control-panel",
                        children=[
                            html.Div("MISSION ROUTE", className="dt-kicker"),
                            html.Label("Origin", className="dt-control-label"),
                            dcc.Dropdown(
                                id="dt-origin",
                                value="BOM",
                                clearable=False,
                                options=[
                                    {"label": f"{code} — {airport['name']}", "value": code}
                                    for code, airport in AIRPORTS.items()
                                ],
                                className="dt-dropdown",
                            ),
                            html.Label("Destination", className="dt-control-label"),
                            dcc.Dropdown(
                                id="dt-destination",
                                value="LHR",
                                clearable=False,
                                options=[
                                    {"label": f"{code} — {airport['name']}", "value": code}
                                    for code, airport in AIRPORTS.items()
                                ],
                                className="dt-dropdown",
                            ),
                            html.Label("Waypoint pin", className="dt-control-label"),
                            dcc.Dropdown(
                                id="dt-waypoint",
                                value=None,
                                clearable=True,
                                placeholder="Optional reroute",
                                options=[
                                    {"label": f"{code} — {airport['name']}", "value": code}
                                    for code, airport in AIRPORTS.items()
                                ],
                                className="dt-dropdown",
                            ),
                            html.Label("Operational layers", className="dt-control-label"),
                            dcc.Checklist(
                                id="dt-weather-layers",
                                value=["CAT"],
                                options=[
                                    {"label": " 250 hPa jet stream", "value": "JET"},
                                    {"label": " CAT / convective storms", "value": "CAT"},
                                    {"label": " ICAO gate compatibility", "value": "GATE"},
                                ],
                                className="dt-checklist",
                            ),
                        ],
                    ),
                    html.Div(
                        className="dt-route-panel",
                        children=[
                            html.Div(
                                className="dt-panel-head",
                                children=[
                                    html.Div("MISSION GEOMETRY", className="dt-kicker"),
                                    html.Div("Great-circle + adjusted route", className="dt-tag"),
                                ],
                            ),
                            dcc.Graph(
                                id="dt-route-map",
                                className="dt-route-map",
                                config={"responsive": True, "displayModeBar": True},
                            ),
                            (
                                dol.Map(
                                    id="dt-openlayers-map",
                                    center=[72.87, 19.07],
                                    zoom=3,
                                    style={
                                        "height": "360px",
                                        "width": "100%",
                                        "borderRadius": "12px",
                                    },
                                    children=[
                                        dol.TileLayer(
                                            id="dt-route-osm",
                                            source="OSM",
                                        ),
                                        dol.VectorLayer(
                                            id="dt-route-line",
                                            data=route_line_geojson("BOM", "LHR", None),
                                            clusterDistance=0,
                                        ),
                                        dol.VectorLayer(
                                            id="dt-route-vector",
                                            data=route_points_geojson("BOM", "LHR", None),
                                            clusterDistance=0,
                                            selectedStyle={"fillColor": "#67d8ea", "radius": 8},
                                        ),
                                        dol.VectorLayer(
                                            id="dt-route-hazards",
                                            data=route_hazard_geojson(["CAT"]),
                                            clusterDistance=0,
                                        ),
                                        dol.SelectInteraction(
                                            id="dt-route-select",
                                            layerId="dt-route-vector",
                                        ),
                                    ],
                                )
                                if HAS_OPENLAYERS
                                else html.Div(
                                    "OpenLayers adapter not loaded",
                                    className="dt-integration-fallback",
                                )
                            ),
                            (
                                dex.DashEChartsX(
                                    id="dt-route-echarts",
                                    option=route_echarts_option(),
                                    theme="dark",
                                    renderer="canvas",
                                    style={"height": "260px", "width": "100%"},
                                )
                                if HAS_ECHARTSX
                                else html.Div(
                                    "EChartsX adapter not loaded",
                                    className="dt-integration-fallback",
                                )
                            ),
                        ],
                    ),
                ],
            ),
            html.Div(id="dt-route-summary", className="dt-metric-grid"),
            workflow_controls("route"),
        ],
    )


def finance_page() -> html.Section:
    market_stream = (
        LogStream(
            id="dt-market-stream",
            url="/stream/market",
            format="ndjson",
            max_items=300,
            max_bytes=2 * 1024 * 1024,
            overflow_policy="drop-oldest",
            throttle_ms=500,
            height="180px",
            close_on_done=True,
        )
        if HAS_STREAMS
        else html.Div("Monte Carlo stream adapter unavailable", className="dt-unavailable")
    )
    return html.Section(
        className="dt-page-inner",
        children=[
            page_header(
                "04",
                "QUANTITATIVE FINANCE",
                "Fleet economics & risk",
                "Illustrative acquisition, fuel, carbon, maintenance, "
                "and gate-risk screening for candidate comparison.",
            ),
            html.Div(
                className="dt-finance-layout",
                children=[
                    html.Div(
                        className="dt-control-panel",
                        children=[
                            html.Div("FLEET VARIABLES", className="dt-kicker"),
                            control_slider("dt-fleet-size", "Fleet order", 10, 150, 40, 1, ""),
                            control_slider(
                                "dt-capex-premium",
                                "Actuator CAPEX premium",
                                1.5,
                                6.5,
                                3.5,
                                0.1,
                                "M",
                            ),
                            control_slider("dt-wacc", "WACC", 6.0, 12.0, 8.5, 0.5, "%"),
                            html.Div("Jet-A1 fuel price range", className="dt-control-label"),
                            dcc.RangeSlider(
                                id="dt-fuel-range",
                                min=1.80,
                                max=4.50,
                                step=0.05,
                                value=[2.20, 3.40],
                                tooltip={"placement": "bottom", "always_visible": True},
                                className="dt-range",
                            ),
                            html.Div("Carbon tax range", className="dt-control-label"),
                            dcc.RangeSlider(
                                id="dt-carbon-range",
                                min=50,
                                max=220,
                                step=10,
                                value=[80, 180],
                                tooltip={"placement": "bottom", "always_visible": True},
                                className="dt-range",
                            ),
                            html.Div(
                                "CUSTOM COST / CREDIT",
                                className="dt-kicker dt-section-kicker",
                            ),
                            dcc.Input(
                                id="dt-cost-name",
                                type="text",
                                placeholder="EU ETS / CORSIA",
                                className="dt-input",
                            ),
                            dcc.Input(
                                id="dt-cost-amount",
                                type="number",
                                placeholder="Annual amount USD",
                                className="dt-input",
                            ),
                            html.Button(
                                "+ Add custom line",
                                id="dt-add-cost",
                                n_clicks=0,
                                className="dt-btn dt-btn-secondary",
                            ),
                            html.Div(id="dt-custom-cost-list", className="dt-cost-list"),
                            html.Button(
                                "Run 5,000-path model",
                                id="dt-run-finance",
                                n_clicks=0,
                                className="dt-btn dt-btn-primary dt-full-btn",
                            ),
                        ],
                    ),
                    html.Div(
                        className="dt-finance-panel",
                        children=[
                            html.Div(
                                className="dt-panel-head",
                                children=[
                                    html.Div("MONTE CARLO CONVERGENCE", className="dt-kicker"),
                                    html.Div("P10 / P50 / P90", className="dt-tag"),
                                ],
                            ),
                            market_stream,
                            html.Div(id="dt-finance-metrics", className="dt-metric-grid"),
                            dcc.Graph(
                                id="dt-market-stream-chart",
                                className="dt-stream-chart",
                                config={"responsive": True, "displayModeBar": False},
                            ),
                            dcc.Interval(
                                id="dt-market-history-tick",
                                interval=1000,
                                n_intervals=0,
                                disabled=True,
                            ),
                        ],
                    ),
                ],
            ),
            html.Div(
                className="dt-finance-charts",
                children=[
                    html.Div(
                        [
                            html.Div("CASH-FLOW BRIDGE", className="dt-kicker"),
                            dcc.Graph(id="dt-waterfall", className="dt-chart"),
                        ],
                        className="dt-chart-panel",
                    ),
                    html.Div(
                        [
                            html.Div("NPV DISTRIBUTION", className="dt-kicker"),
                            dcc.Graph(id="dt-npv-distribution", className="dt-chart"),
                        ],
                        className="dt-chart-panel",
                    ),
                ],
            ),
            workflow_controls("finance"),
        ],
    )


def audit_page() -> html.Section:
    return html.Section(
        className="dt-page-inner",
        children=[
            page_header(
                "05",
                "SYSTEMS GOVERNANCE",
                "Executive trade-off audit",
                "Compare saved candidates, validate compliance gates, "
                "preserve lineage, and export the digital-thread dossier.",
            ),
            html.Div(
                className="dt-audit-layout",
                children=[
                    html.Div(
                        className="dt-control-panel",
                        children=[
                            html.Div("CANDIDATE SNAPSHOT", className="dt-kicker"),
                            dcc.Input(
                                id="dt-snapshot-name",
                                type="text",
                                value="AR-22 Laminar",
                                className="dt-input",
                            ),
                            html.Button(
                                "Save candidate",
                                id="dt-save-snapshot",
                                n_clicks=0,
                                className="dt-btn dt-btn-primary dt-full-btn",
                            ),
                            html.Div(id="dt-snapshot-status", className="dt-snapshot-status"),
                            html.Div("GOVERNANCE GATES", className="dt-kicker dt-section-kicker"),
                            dcc.Checklist(
                                id="dt-signoff-gates",
                                value=["flutter", "gate"],
                                options=[
                                    {"label": " Flutter margin ≥ 15%", "value": "flutter"},
                                    {"label": " ICAO Code C gate verified", "value": "gate"},
                                    {"label": " P10 NPV > $0", "value": "p10"},
                                ],
                                className="dt-checklist",
                            ),
                            html.Label("Lead engineer notes", className="dt-control-label"),
                            dcc.Textarea(
                                id="dt-lead-notes",
                                value="",
                                placeholder="Review findings and sign-off rationale...",
                                className="dt-textarea",
                            ),
                            html.Button(
                                "Export digital-thread dossier",
                                id="dt-export-dossier",
                                n_clicks=0,
                                className="dt-btn dt-btn-primary dt-full-btn",
                            ),
                            html.Div(
                                "Native download: dcc.Download",
                                className="dt-integration-fallback",
                            ),
                        ],
                    ),
                    html.Div(
                        className="dt-audit-panel",
                        children=[
                            html.Div(
                                [
                                    html.Div("PARETO RADAR", className="dt-kicker"),
                                    dcc.Graph(
                                        id="dt-radar-chart",
                                        className="dt-audit-chart",
                                        config={"responsive": True},
                                    ),
                                ],
                                className="dt-chart-panel",
                            ),
                            html.Div(
                                [
                                    html.Div("DIGITAL THREAD LINEAGE", className="dt-kicker"),
                                    dcc.Graph(
                                        id="dt-lineage-chart",
                                        className="dt-audit-chart",
                                        config={"responsive": True},
                                    ),
                                ],
                                className="dt-chart-panel",
                            ),
                        ],
                    ),
                ],
            ),
            html.Div(id="dt-comparison-table", className="dt-comparison-table"),
            workflow_controls("audit"),
        ],
    )


def docs_page() -> html.Section:
    ecosystem_rows = [
        ("dash-streams", "Active", "Solver residual and market convergence streams"),
        (
            "dash-openlayers",
            "Active" if HAS_OPENLAYERS else "Available to install",
            "Geospatial map, vector routes, and CAT polygons",
        ),
        (
            "dash-echartsx",
            "Active" if HAS_ECHARTSX else "Available to install",
            "Mission profile and scientific chart surface",
        ),
        (
            "dash-downloader",
            "Native fallback",
            "Dossier and downloadable report lifecycle",
        ),
        (
            "dash-fileuploader",
            "Native dcc.Upload adapter",
            "Swap in package-specific uploader props",
        ),
    ]
    return html.Section(
        className="dt-page-inner",
        children=[
            page_header(
                "06",
                "APPLICATION GUIDE",
                "How the digital thread works",
                "A user-facing explanation of the simulation, state, lineage, "
                "streaming, and deployment model.",
            ),
            html.Div(
                className="dt-docs-grid",
                children=[
                    html.Article(
                        className="dt-doc-card",
                        children=[
                            html.Div("01 / GEOMETRY", className="dt-kicker"),
                            html.H3("Parametric wing & gate envelope"),
                            html.P(
                                "The geometry step defines wingspan, aspect ratio, sweep, taper, "
                                "hinge station, material, and folding angle. It generates a mesh, "
                                "wing-mass estimate, folded-span gate code, "
                                "and chord/moment profile."
                            ),
                        ],
                    ),
                    html.Article(
                        className="dt-doc-card",
                        children=[
                            html.Div("02 / AERODYNAMICS", className="dt-kicker"),
                            html.H3("Cruise & aeroelastic surrogate"),
                            html.P(
                                "The solver sweep connects Mach, altitude, angle of attack, "
                                "contamination, and gust-load alleviation to clean and operational "
                                "L/D, operating Mach, and flutter margin."
                            ),
                        ],
                    ),
                    html.Article(
                        className="dt-doc-card",
                        children=[
                            html.Div("03 / ROUTES", className="dt-kicker"),
                            html.H3("Global mission logistics"),
                            html.P(
                                "Airport and waypoint selections create great-circle or adjusted "
                                "routes, fuel estimates, turnaround penalties, CO₂ savings, "
                                "and CAT/gate overlays."
                            ),
                        ],
                    ),
                    html.Article(
                        className="dt-doc-card",
                        children=[
                            html.Div("04 / FINANCE", className="dt-kicker"),
                            html.H3("Fleet risk & NPV"),
                            html.P(
                                "Fleet, CAPEX, WACC, fuel, carbon, hinge-maintenance, and custom "
                                "cost assumptions feed a deterministic "
                                "5,000-path Monte Carlo model."
                            ),
                        ],
                    ),
                    html.Article(
                        className="dt-doc-card",
                        children=[
                            html.Div("05 / GOVERNANCE", className="dt-kicker"),
                            html.H3("Candidate audit & lineage"),
                            html.P(
                                "Snapshots preserve each step's state. Radar, comparison, and "
                                "lineage views expose cross-domain trade-offs "
                                "and engineering sign-off."
                            ),
                        ],
                    ),
                    html.Article(
                        className="dt-doc-card",
                        children=[
                            html.Div("ARCHITECTURE", className="dt-kicker"),
                            html.H3("Synthetic, standalone, and extensible"),
                            html.P(
                                "The app runs without external APIs. "
                                "Replace generators and streams "
                                "with Vortex-Lattice, CFD, ADS-B, weather, or enterprise datastore "
                                "backends while preserving the page and state contracts."
                            ),
                        ],
                    ),
                ],
            ),
            html.Div(
                className="dt-integration-table",
                children=[
                    html.Div("ECOSYSTEM EXTENSIBILITY", className="dt-kicker"),
                    html.Table(
                        [
                            html.Thead(
                                html.Tr(
                                    [
                                        html.Th("Library"),
                                        html.Th("Status"),
                                        html.Th("Role"),
                                    ]
                                )
                            ),
                            html.Tbody(
                                [
                                    html.Tr(
                                        [
                                            html.Td(name),
                                            html.Td(status),
                                            html.Td(role),
                                        ]
                                    )
                                    for name, status, role in ecosystem_rows
                                ]
                            ),
                        ],
                        className="dt-table",
                    ),
                ],
            ),
            html.Div(
                className="dt-deploy-callout",
                children=[
                    html.Div("RUNTIME ARCHITECTURE", className="dt-kicker"),
                    html.H2("Standalone, stateful, and extensible"),
                    html.P(
                        "Each page reads from the same session digital thread. "
                        "Synthetic engines can be replaced by CFD, Vortex-Lattice, "
                        "weather, ADS-B, or enterprise datastore services without "
                        "changing the route and state contracts."
                    ),
                ],
            ),
            workflow_controls("docs"),
        ],
    )


app = create_app()


if __name__ == "__main__":
    app.run(
        host=os.environ.get("DASH_HOST", "127.0.0.1"),
        port=int(os.environ.get("AERO_PORT", os.environ.get("PORT", "8056"))),
        debug=os.environ.get("DASH_DEBUG", "false").lower() == "true",
    )

"""Standalone test app for dash-openlayers: GeoJSON, drawing tools, callbacks & edge cases."""

from __future__ import annotations

import json
import random
from typing import Any

from dash import Dash, Input, Output, callback_context, dcc, html

try:
    import dash_openlayers as dol

    HAS_OPENLAYERS = True
except ImportError:
    dol = None
    HAS_OPENLAYERS = False


def sample_geojson(count: int = 25, spread: float = 0.08) -> dict[str, Any]:
    """Generate valid GeoJSON centered around Pune (18.5204, 73.8567)."""
    features = []
    for i in range(count):
        lon = 73.8567 + random.uniform(-spread, spread)
        lat = 18.5204 + random.uniform(-spread, spread)
        features.append(
            {
                "type": "Feature",
                "id": f"pt-{i}",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {"name": f"Sensor {i}", "value": round(random.uniform(0, 100), 2)},
            }
        )
    return {"type": "FeatureCollection", "features": features}


EDGE_CASE_PAYLOADS: dict[str, Any] = {
    "normal_25": lambda: sample_geojson(25),
    "empty_fc": lambda: {"type": "FeatureCollection", "features": []},
    "dense_1000": lambda: sample_geojson(1000, spread=0.25),
    "invalid_coords": lambda: {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": "bad-1",
                "geometry": {"type": "Point", "coordinates": [999.0, -999.0]},
                "properties": {"note": "Out-of-bounds lat/lon"},
            }
        ],
    },
    "null_geometry": lambda: {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": "null-geom",
                "geometry": None,
                "properties": {"note": "Null geometry edge case"},
            }
        ],
    },
    "unicode_props": lambda: {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": "uni-1",
                "geometry": {"type": "Point", "coordinates": [73.8567, 18.5204]},
                "properties": {"name": "पुणे / Pune 🚀 <script>alert(1)</script>"},
            }
        ],
    },
}


def build_layout() -> html.Div:
    status_badge = (
        html.Span("dash-openlayers loaded", style={"color": "#16a34a", "fontWeight": 600})
        if HAS_OPENLAYERS
        else html.Span(
            "dash-openlayers not installed (running payload/callback harness only)",
            style={"color": "#d97706", "fontWeight": 600},
        )
    )

    map_area = (
        html.Div(
            id="ol-map-container",
            children=html.Pre(
                "Install dash-openlayers and mount your Map component here.",
                style={
                    "background": "#0f172a",
                    "color": "#e2e8f0",
                    "padding": 16,
                    "borderRadius": 6,
                },
            ),
        )
        if not HAS_OPENLAYERS
        else html.Div(
            id="ol-map-container",
            children=dol.Map(
                id="ol-map",
                center=[73.8567, 18.5204],
                zoom=10,
                style={"height": "420px", "width": "100%"},
                children=[
                    dol.TileLayer(id="ol-osm", source="OSM"),
                    dol.VectorLayer(
                        id="ol-places",
                        data=EDGE_CASE_PAYLOADS["normal_25"](),
                        clusterDistance=20,
                        selectedStyle={"fillColor": "#f97316", "radius": 8},
                    ),
                    dol.SelectInteraction(id="ol-select", layerId="ol-places"),
                ],
            ),
        )
    )

    return html.Div(
        style={"fontFamily": "sans-serif", "padding": 16, "maxWidth": 1200, "margin": "0 auto"},
        children=[
            html.H2("dash-openlayers — Feature & Edge-Case Test Bench"),
            html.Div(["Status: ", status_badge], style={"marginBottom": 12}),
            html.Div(
                style={"display": "flex", "gap": 12, "flexWrap": "wrap", "marginBottom": 12},
                children=[
                    dcc.Dropdown(
                        id="ol-payload-mode",
                        value="normal_25",
                        clearable=False,
                        style={"minWidth": 260},
                        options=[
                            {"label": "Normal (25 GeoJSON points)", "value": "normal_25"},
                            {"label": "Empty FeatureCollection", "value": "empty_fc"},
                            {"label": "High Density (1,000 points)", "value": "dense_1000"},
                            {"label": "Out-of-bounds Coordinates", "value": "invalid_coords"},
                            {"label": "Null Geometry Feature", "value": "null_geometry"},
                            {
                                "label": "Unicode & XSS String in Properties",
                                "value": "unicode_props",
                            },
                        ],
                    ),
                    dcc.Dropdown(
                        id="ol-draw-mode",
                        value="None",
                        clearable=False,
                        style={"minWidth": 180},
                        options=[
                            {"label": f"Draw: {m}", "value": m}
                            for m in ["None", "Point", "LineString", "Polygon"]
                        ],
                    ),
                    html.Button("Regenerate Payload", id="ol-regen-btn", n_clicks=0),
                ],
            ),
            map_area,
            html.H4("Callback & Payload Inspector", style={"marginTop": 16}),
            html.Pre(
                id="ol-inspector",
                style={
                    "background": "#0f172a",
                    "color": "#a5f3fc",
                    "padding": 12,
                    "borderRadius": 6,
                    "maxHeight": 280,
                    "overflowY": "auto",
                    "fontSize": 12,
                },
            ),
        ],
    )


def register_callbacks(app: Dash) -> None:
    @app.callback(
        Output("ol-places", "data"),
        Output("ol-inspector", "children"),
        Input("ol-payload-mode", "value"),
        Input("ol-draw-mode", "value"),
        Input("ol-regen-btn", "n_clicks"),
    )
    def update_payload(mode: str, draw_mode: str, _n_clicks: int):
        factory = EDGE_CASE_PAYLOADS.get(mode, EDGE_CASE_PAYLOADS["normal_25"])
        payload = factory()
        summary = {
            "triggered_by": callback_context.triggered_id,
            "mode": mode,
            "draw_mode": draw_mode,
            "feature_count": len(payload.get("features", [])),
            "sample_feature": payload["features"][0] if payload.get("features") else None,
        }
        return payload, json.dumps(summary, indent=2, ensure_ascii=False)


def create_app() -> Dash:
    app = Dash(__name__, suppress_callback_exceptions=True)
    app.layout = build_layout()
    register_callbacks(app)
    return app


if __name__ == "__main__":
    create_app().run(debug=True, port=8051)

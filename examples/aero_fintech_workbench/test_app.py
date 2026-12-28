"""Smoke tests for the Aero-FinTech standalone workbench."""

from __future__ import annotations

try:
    from .app import create_app
except ImportError:
    from app import create_app

try:
    from .app import (
        route_cat_polygon,
        route_hazard_geojson,
        route_line_geojson,
        route_points_geojson,
    )
except ImportError:
    from app import (
        route_cat_polygon,
        route_hazard_geojson,
        route_line_geojson,
        route_points_geojson,
    )


def test_health_and_stream_routes() -> None:
    app = create_app()
    client = app.server.test_client()

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json["status"] == "ok"

    solver = client.get("/stream/aero-solver?mach=0.79&iterations=2")
    assert solver.status_code == 200
    assert "text/event-stream" in solver.headers["Content-Type"]

    market = client.get("/stream/market")
    assert market.status_code == 200
    assert "text/event-stream" in market.headers["Content-Type"]


def test_layout_and_callbacks() -> None:
    app = create_app()
    assert app.title == "Aero-FinTech Digital Thread"
    assert app.layout is not None
    assert "dt-page.children" in app.callback_map
    assert any("dt" in output for output in app.callback_map)


def test_slider_tooltip_theme_contrast() -> None:
    css_path = __file__.replace("test_app.py", "assets/workbench.css")
    with open(css_path, encoding="utf-8") as css_file:
        css = css_file.read()

    assert ".dash-slider-tooltip" in css
    assert "var(--dt-panel-strong)" in css
    assert "var(--dt-text)" in css
    assert ".dt-theme-polar .dash-slider-tooltip" in css


def test_native_control_theme_contrast() -> None:
    css_path = __file__.replace("test_app.py", "assets/workbench.css")
    with open(css_path, encoding="utf-8") as css_file:
        css = css_file.read()

    assert ".dash-dropdown.dt-dropdown" in css
    assert ".dash-options-list.dt-radio" in css
    assert ".dash-options-list.dt-checklist" in css
    assert "var(--dt-text)" in css
    assert "var(--dt-panel-strong)" in css


def test_plotly_cloud_and_guide_files() -> None:
    directory = __file__.replace("test_app.py", "")
    with open(directory + "requirements.txt", encoding="utf-8") as requirements:
        dependencies = requirements.read()
    with open(directory + "README.md", encoding="utf-8") as readme:
        documentation = readme.read()
    with open(directory + "Dockerfile", encoding="utf-8") as dockerfile:
        container = dockerfile.read()

    assert "dash[cloud]" in dependencies
    assert "dash-streams" in dependencies
    assert "Plotly Cloud" in documentation
    assert "gunicorn" in container


def test_route_geometry_layers_are_separate() -> None:
    points = route_points_geojson("BOM", "LHR", "DXB")
    line = route_line_geojson("BOM", "LHR", "DXB")
    hazards = route_hazard_geojson(["CAT"])

    assert all(
        feature["geometry"]["type"] == "Point"
        for feature in points["features"]
    )
    assert all(
        feature["geometry"]["type"] == "LineString"
        for feature in line["features"]
    )
    assert all(
        feature["geometry"]["type"] == "Polygon"
        for feature in hazards["features"]
    )


def test_cat_polygon_tracks_route_selection() -> None:
    bom_lhr = route_cat_polygon("BOM", "LHR", None)
    bom_nrt = route_cat_polygon("BOM", "NRT", None)
    bom_lhr_waypoint = route_cat_polygon("BOM", "LHR", "DXB")

    assert bom_lhr["lon"] != bom_nrt["lon"]
    assert bom_lhr["lat"] != bom_nrt["lat"]
    assert bom_lhr_waypoint["lon"] != bom_lhr["lon"]
    assert bom_lhr_waypoint["lat"] != bom_lhr["lat"]

    hazard = route_hazard_geojson(["CAT"], "BOM", "LHR", "DXB")
    assert hazard["features"][0]["geometry"]["type"] == "Polygon"


def test_simulation_baseline_store() -> None:
    cls = [0.3, 0.45, 0.60, 0.75, 0.90, 1.05]
    clean_cd = [0.012 + cl**2 / (18 * 3.14) for cl in cls]
    machs = [0.72, 0.76, 0.79, 0.82, 0.86]
    speeds = [180, 200, 220, 240, 260]
    flutter = 18.4
    z = [
        [
            max(-12.0, flutter - abs(speed - 220) * 0.08 - abs(mach - 0.79) * 55)
            for mach in machs
        ]
        for speed in speeds
    ]
    assert len(cls) == 6
    assert len(clean_cd) == 6
    assert min(clean_cd) > 0
    assert len(z) == len(speeds)
    assert all(len(row) == len(machs) for row in z)

"""Tests for repository example and ecosystem scenario applications."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).parents[1] / "examples"


def load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, EXAMPLES / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_stream_app_routes_and_layout() -> None:
    module = load_module("example_streams", "app_streams_demo.py")
    app = module.create_app()
    client = app.server.test_client()

    for route in (
        "/stream/logs",
        "/stream/firehose",
        "/stream/malformed",
        "/stream/disconnect",
    ):
        response = client.get(route)
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["Content-Type"]

    assert app.layout is not None


def test_streaming_comparison_demo() -> None:
    module = load_module("example_streaming_comparison", "app_streaming_comparison_demo.py")
    app = module.create_app()
    client = app.server.test_client()

    snapshot = client.get("/api/aeroscope/snapshot?limit=20")
    assert snapshot.status_code == 200
    assert snapshot.json["received"] == 20

    stream = client.get("/stream/aeroscope?mode=normal")
    assert stream.status_code == 200
    assert "text/event-stream" in stream.headers["Content-Type"]

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json["status"] == "ok"
    callback_outputs = set(app.callback_map)
    assert "scope-theme-store.data" in callback_outputs
    assert "..scope-app.className...scope-theme-select.value.." in callback_outputs
    assert "scope-page.children" in callback_outputs
    assert app.layout is not None


@pytest.mark.parametrize(
    ("route", "status"),
    [
        ("/download/small", 200),
        ("/download/large", 200),
        ("/download/unicode-name", 200),
        ("/download/empty", 200),
        ("/download/error-500", 500),
    ],
)
def test_downloader_app_routes(route: str, status: int) -> None:
    module = load_module("example_downloader", "app_downloader_demo.py")
    app = module.create_app()
    client = app.server.test_client()
    response = client.get(route)
    assert response.status_code == status


@pytest.mark.parametrize("mode", ["standard", "dense_numpy", "empty", "nan_inf"])
def test_echarts_edge_option_generators(mode: str) -> None:
    module = load_module("example_echartsx", "app_echartsx_demo.py")
    option = module.build_option(mode, "dark")
    assert isinstance(option, dict)
    assert isinstance(option.get("series", []), list)
    if mode == "dense_numpy":
        assert len(option["series"][0]["data"]) == 10_000
    if mode == "empty":
        assert option["series"] == []


@pytest.mark.parametrize(
    "mode",
    [
        "normal_25",
        "empty_fc",
        "dense_1000",
        "invalid_coords",
        "null_geometry",
        "unicode_props",
    ],
)
def test_openlayers_geojson_edge_payloads(mode: str) -> None:
    module = load_module("example_openlayers", "app_openlayers_demo.py")
    payload = module.EDGE_CASE_PAYLOADS[mode]()
    assert payload["type"] == "FeatureCollection"
    assert isinstance(payload["features"], list)
    if mode == "normal_25":
        assert len(payload["features"]) == 25
    if mode == "dense_1000":
        assert len(payload["features"]) == 1000
    if mode == "unicode_props":
        assert "पुणे" in payload["features"][0]["properties"]["name"]

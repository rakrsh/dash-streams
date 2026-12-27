"""Repository tests for the weather observatory example."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).parents[1] / "examples"


def load_weather_app():
    spec = importlib.util.spec_from_file_location(
        "repository_weather_app",
        EXAMPLES / "app.py",
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.app


@pytest.fixture()
def weather_app():
    return load_weather_app()


def test_weather_layout_and_callback_surface(weather_app) -> None:
    assert weather_app.layout is not None
    assert hasattr(weather_app, "server")


def test_weather_health_endpoint(weather_app) -> None:
    client = weather_app.server.test_client()
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {
        "status": "ok",
        "service": "dash-streams-weather",
    }


def test_weather_stream_stats_callback_exposes_bounded_metrics(weather_app) -> None:
    module_name = weather_app.server.import_name
    del module_name

    import runpy

    namespace = runpy.run_path(str(EXAMPLES / "app.py"))
    callback = namespace["update_stream_status"]
    state, css_class, children = callback(
        "streaming",
        {
            "received": 2000,
            "buffered": 500,
            "dropped": 1500,
            "parseErrors": 0,
            "bytes": 32768,
        },
        "2000",
    )

    assert state == "streaming"
    assert "pill-live" in css_class
    labels = [child.children for child in children]
    assert "2,000 frames" in labels
    assert "500 / 500 buffered" in labels
    assert "1,500 dropped" in labels
    assert "32,768 bytes" in labels


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        ("empty_fc", []),
        ("invalid_coords", [999.0]),
        ("null_geometry", [None]),
    ],
)
def test_weather_geojson_edge_cases(mode: str, expected: object) -> None:
    # Import the public GeoJSON helper through the app module namespace.
    from examples.services.weather_client import stations_geojson

    payload = stations_geojson(mode)
    features = payload["features"]
    if mode == "empty_fc":
        assert features == expected
    elif mode == "invalid_coords":
        assert features[0]["geometry"]["coordinates"][0] == expected[0]
    else:
        assert features[0]["geometry"] is expected[0]


def test_weather_exports_and_sse_routes(weather_app) -> None:
    client = weather_app.server.test_client()

    csv_response = client.get("/api/weather/export.csv?station=pune&days=1")
    assert csv_response.status_code == 200
    assert "timestamp,station,temp_c" in csv_response.get_data(as_text=True)

    ndjson_response = client.get("/api/weather/export.ndjson?station=pune")
    assert ndjson_response.status_code == 200
    assert "application/x-ndjson" in ndjson_response.headers["Content-Type"]

    empty_response = client.get("/api/weather/export-empty.bin")
    assert empty_response.status_code == 200
    assert empty_response.data == b""

    error_response = client.get("/api/weather/export-500")
    assert error_response.status_code == 500

    malformed = client.get("/stream/weather?station=pune&mode=malformed")
    assert malformed.status_code == 200
    malformed_body = malformed.get_data(as_text=True)
    assert "{corrupt-json-frame" in malformed_body
    assert "keepalive-proxy" in malformed_body


def test_weather_sse_isolated_instances_resume_last_event_id_independently() -> None:
    first_app = load_weather_app()
    second_app = load_weather_app()
    first_client = first_app.server.test_client()
    second_client = second_app.server.test_client()

    first = first_client.get(
        "/stream/weather?station=pune&mode=disconnect",
        headers={"Last-Event-ID": "41"},
    )
    assert first.status_code == 200
    first_body = first.get_data(as_text=True)

    second = second_client.get(
        "/stream/weather?station=pune&mode=disconnect",
        headers={"Last-Event-ID": "100"},
    )

    assert second.status_code == 200
    second_body = second.get_data(as_text=True)
    assert "id: 42" in first_body
    assert "id: 44" in first_body
    assert "id: 101" in second_body
    assert "id: 103" in second_body

    invalid_cursor = second_client.get(
        "/stream/weather?station=pune&mode=disconnect",
        headers={"Last-Event-ID": "not-a-cursor"},
    )
    assert invalid_cursor.status_code == 200
    assert "id: 1" in invalid_cursor.get_data(as_text=True)


def test_weather_synthetic_fallback_is_deterministic() -> None:
    from examples.services.weather_client import STATIONS, _synthetic_weather

    first = _synthetic_weather(STATIONS["pune"], hours=24)
    second = _synthetic_weather(STATIONS["pune"], hours=24)
    assert first["source"] == "synthetic-fallback"
    assert len(first["hourly"]["time"]) == 24
    assert first["current"]["temperature_2m"] == second["current"]["temperature_2m"]

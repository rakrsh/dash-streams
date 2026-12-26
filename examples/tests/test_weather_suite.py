"""Tests for Open-Meteo fallback, GeoJSON edge cases, exports, and SSE endpoints."""

from examples.app import app
from examples.services.weather_client import stations_geojson


def test_geojson_edge_cases() -> None:
    assert stations_geojson("empty_fc")["features"] == []
    oob = stations_geojson("invalid_coords")["features"]
    assert oob[0]["geometry"]["coordinates"] == [999.0, -999.0]
    null_g = stations_geojson("null_geometry")["features"]
    assert null_g[0]["geometry"] is None


def test_export_and_sse_routes() -> None:
    client = app.server.test_client()
    csv_res = client.get("/api/weather/export.csv?station=pune&days=1")
    assert csv_res.status_code == 200
    assert "timestamp,station,temp_c" in csv_res.get_data(as_text=True)

    assert client.get("/api/weather/export-empty.bin").data == b""
    assert client.get("/api/weather/export-500").status_code == 500

    sse_malformed = client.get("/stream/weather?station=pune&mode=malformed")
    assert sse_malformed.status_code == 200
    body = sse_malformed.get_data(as_text=True)
    assert "{corrupt-json-frame" in body
    assert ": keepalive-proxy" in body

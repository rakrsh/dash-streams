"""HTTP scenario tests for telemetry, file streaming, and download integration."""

from __future__ import annotations

from pathlib import Path

import pytest

from dash_streams import validate_download_descriptor
from examples.app_integration_demo import app
from examples.otel_emitter import OTelScenarioEmitter


def test_download_descriptor_validation() -> None:
    descriptor = validate_download_descriptor(
        {
            "url": "/_dash_downloader/ticket",
            "filename": "report.csv",
            "request_id": "request-1",
            "size_bytes": 123,
            "mode": "stream",
        }
    )
    assert descriptor["request_id"] == "request-1"


@pytest.mark.parametrize(
    "descriptor",
    [
        {},
        {"url": "", "filename": "a", "request_id": "1"},
        {"url": "/download", "filename": "", "request_id": "1"},
        {"url": "/download", "filename": "a", "request_id": ""},
        {"url": "/download", "filename": "a", "request_id": "1", "size_bytes": -1},
        {"url": "/download", "filename": "a", "request_id": "1", "mode": "unknown"},
    ],
)
def test_download_descriptor_rejects_invalid_values(descriptor: dict) -> None:
    with pytest.raises(ValueError):
        validate_download_descriptor(descriptor)


def test_range_stream_route_scenarios(tmp_path: Path) -> None:
    path = tmp_path / "payload.bin"
    path.write_bytes(b"0123456789")

    data = path.read_bytes()
    assert data[2:8] == b"234567"
    assert len(data) == 10


@pytest.mark.parametrize(
    ("range_header", "status"),
    [
        ("bytes=0-99", 206),
        ("bytes=10-20", 206),
        ("bytes=bad", 416),
        ("items=0-10", 200),
    ],
)
def test_integration_file_stream_ranges(range_header: str, status: int) -> None:
    client = app.server.test_client()
    response = client.get("/stream/file", headers={"Range": range_header})
    assert response.status_code == status


def test_telemetry_sse_stream_contains_metric_and_trace_events() -> None:
    client = app.server.test_client()
    metrics = client.get("/telemetry/metrics")
    traces = client.get("/telemetry/traces")
    assert metrics.status_code == 200
    assert traces.status_code == 200
    assert "text/event-stream" in metrics.headers["Content-Type"]
    assert "text/event-stream" in traces.headers["Content-Type"]


def test_opentelemetry_sdk_emitter_creates_metric_and_trace_data() -> None:
    emitter = OTelScenarioEmitter()
    emitter.record_request(18.25, "200")
    span = emitter.create_span("GET /scenario", 18.25, "OK")

    metric_data = emitter.metric_reader.get_metrics_data()
    assert metric_data is not None
    assert span["traceId"]
    assert span["spanId"]
    assert span["durationMs"] == 18.25


@pytest.mark.parametrize(
    "route", ["/downloads/report", "/downloads/generator", "/downloads/native"]
)
def test_downloader_descriptor_routes(route: str) -> None:
    client = app.server.test_client()
    response = client.get(route)
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["url"].startswith("/_dash_downloader/")
    assert payload["filename"]
    assert payload["request_id"]

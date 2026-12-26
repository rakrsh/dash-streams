"""Unit tests for dash-streams Python helpers."""

from pathlib import Path

import pytest

from dash_streams import (
    FileTailSource,
    LogStream,
    SseEvent,
    StreamSparkline,
    StreamTable,
    format_sse,
    parse_last_event_id,
)
from dash_streams.sse import format_heartbeat


def test_format_sse_text_multiline() -> None:
    frame = format_sse(SseEvent(data="line1\nline2", event="log", id="42", retry_ms=1500))
    assert "id: 42\n" in frame
    assert "event: log\n" in frame
    assert "retry: 1500\n" in frame
    assert "data: line1\ndata: line2\n\n" in frame


def test_format_sse_json() -> None:
    frame = format_sse(SseEvent(data={"kind": "metric", "value": 99}))
    assert frame == 'data: {"kind":"metric","value":99}\n\n'


def test_format_heartbeat() -> None:
    assert format_heartbeat() == ": keepalive\n\n"


def test_parse_last_event_id_prefers_header() -> None:
    assert parse_last_event_id({"Last-Event-ID": "101"}, {"cursor": "99"}) == "101"
    assert parse_last_event_id({}, {"cursor": "99"}) == "99"
    assert parse_last_event_id({}, None) is None


def test_log_stream_component_props() -> None:
    component = LogStream(
        id="logs",
        url="/stream/logs",
        format="ndjson",
        max_items=100,
        max_bytes=1024,
        overflow_policy="sample",
        throttle_ms=250,
    )

    payload = component.to_plotly_json()
    assert payload["type"] == "LogStream"
    assert payload["namespace"] == "dash_streams"
    assert payload["props"]["max_items"] == 100
    assert payload["props"]["last_cursor"] is None


def test_log_stream_accepts_ansi_format() -> None:
    component = LogStream(id="logs", url="/stream/logs", format="ansi", row_height=24)
    payload = component.to_plotly_json()
    assert payload["props"]["format"] == "ansi"
    assert payload["props"]["row_height"] == 24


@pytest.mark.parametrize(
    ("keyword", "value"),
    [
        ("format", "csv"),
        ("overflow_policy", "truncate"),
        ("max_items", 0),
        ("max_bytes", 0),
        ("throttle_ms", 0),
    ],
)
def test_log_stream_rejects_invalid_configuration(keyword: str, value: object) -> None:
    kwargs = {"id": "logs", "url": "/stream/logs", keyword: value}
    with pytest.raises(ValueError):
        LogStream(**kwargs)


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ("single line", "data: single line\n\n"),
        ("line1\r\nline2", "data: line1\ndata: line2\n\n"),
        ({"kind": "log", "value": 1}, 'data: {"kind":"log","value":1}\n\n'),
    ],
)
def test_format_sse_payload_variants(data: object, expected: str) -> None:
    assert format_sse(SseEvent(data=data)) == expected


def test_wheel_asset_manifest_is_published() -> None:
    package_root = Path(__file__).parents[1] / "dash_streams"
    assert (package_root / "dash_streams.min.js").is_file()


def test_structured_view_wrappers() -> None:
    table = StreamTable(id="table", url="/table", format="csv")
    sparkline = StreamSparkline(id="metrics", url="/metrics", max_points=100)
    assert table.to_plotly_json()["props"]["format"] == "csv"
    assert sparkline.to_plotly_json()["props"]["max_points"] == 100


def test_file_tail_source_tracks_byte_offsets(tmp_path: Path) -> None:
    source_file = tmp_path / "stream.log"
    source_file.write_bytes(b"first\nsecond\n")
    source = FileTailSource(source_file)

    records, offset = source.read_from(0)
    assert [record.payload for record in records] == ["first", "second"]
    assert offset == len(b"first\nsecond\n")
    assert source.read_from(offset) == ([], offset)

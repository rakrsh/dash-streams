"""Python wrapper for the StreamTable React component."""

from __future__ import annotations

from typing import Any, Dict, Optional

from dash.development.base_component import Component


class StreamTable(Component):
    _namespace = "dash_streams"
    _type = "StreamTable"
    _valid_wildcard_attributes = []
    _prop_names = [
        "id",
        "url",
        "format",
        "max_items",
        "max_bytes",
        "overflow_policy",
        "height",
        "throttle_ms",
        "status",
        "stats",
        "last_cursor",
        "className",
        "style",
        "theme",
        "color_scheme",
        "close_on_done",
    ]

    def __init__(
        self,
        id: str,
        url: str,
        format: str = "ndjson",
        max_items: int = 5000,
        max_bytes: int = 10 * 1024 * 1024,
        overflow_policy: str = "drop-oldest",
        height: str = "400px",
        throttle_ms: int = 500,
        status: Optional[str] = None,
        stats: Optional[Dict[str, Any]] = None,
        last_cursor: Optional[str] = None,
        className: Optional[str] = None,
        style: Optional[Dict[str, Any]] = None,
        theme: Optional[Dict[str, Any]] = None,
        color_scheme: str = "auto",
        close_on_done: bool = False,
    ) -> None:
        if color_scheme not in {"auto", "light", "dark"}:
            raise ValueError("color_scheme must be 'auto', 'light', or 'dark'")
        if format not in {"ndjson", "csv"}:
            raise ValueError("format must be 'ndjson' or 'csv'")
        super().__init__(
            id=id,
            url=url,
            format=format,
            max_items=max_items,
            max_bytes=max_bytes,
            overflow_policy=overflow_policy,
            height=height,
            throttle_ms=throttle_ms,
            status=status,
            stats=stats,
            last_cursor=last_cursor,
            className=className,
            style=style,
            theme=theme,
            color_scheme=color_scheme,
            close_on_done=close_on_done,
        )

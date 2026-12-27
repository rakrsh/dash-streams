"""Python wrapper for the dash-streams LogStream React component."""

from __future__ import annotations

from typing import Any, Dict, Optional

from dash.development.base_component import Component


class LogStream(Component):
    """Bounded, browser-side streaming log viewer."""

    _namespace = "dash_streams"
    _type = "LogStream"
    _valid_wildcard_attributes = []
    _prop_names = [
        "id",
        "url",
        "format",
        "headers",
        "max_items",
        "max_bytes",
        "overflow_policy",
        "paused",
        "height",
        "row_height",
        "throttle_ms",
        "close_on_done",
        "status",
        "stats",
        "last_cursor",
        "error",
        "className",
        "style",
        "theme",
        "color_scheme",
    ]

    def __init__(
        self,
        id: str,
        url: str,
        format: str = "text",
        headers: Optional[Dict[str, str]] = None,
        max_items: int = 5000,
        max_bytes: int = 10 * 1024 * 1024,
        overflow_policy: str = "drop-oldest",
        paused: bool = False,
        height: str = "400px",
        row_height: int = 18,
        throttle_ms: int = 500,
        close_on_done: bool = False,
        status: Optional[str] = None,
        stats: Optional[Dict[str, Any]] = None,
        last_cursor: Optional[str] = None,
        error: Optional[str] = None,
        className: Optional[str] = None,
        style: Optional[Dict[str, Any]] = None,
        theme: Optional[Dict[str, Any]] = None,
        color_scheme: str = "auto",
    ) -> None:
        if color_scheme not in {"auto", "light", "dark"}:
            raise ValueError("color_scheme must be 'auto', 'light', or 'dark'")
        if format not in {"text", "ansi", "ndjson", "raw"}:
            raise ValueError("format must be 'text', 'ansi', 'ndjson', or 'raw'")
        if overflow_policy not in {"drop-oldest", "sample", "pause-upstream"}:
            raise ValueError("overflow_policy must be 'drop-oldest', 'sample', or 'pause-upstream'")
        if max_items <= 0:
            raise ValueError("max_items must be greater than zero")
        if max_bytes <= 0:
            raise ValueError("max_bytes must be greater than zero")
        if throttle_ms <= 0:
            raise ValueError("throttle_ms must be greater than zero")
        if row_height <= 0:
            raise ValueError("row_height must be greater than zero")

        super().__init__(
            id=id,
            url=url,
            format=format,
            headers=headers or {},
            max_items=max_items,
            max_bytes=max_bytes,
            overflow_policy=overflow_policy,
            paused=paused,
            height=height,
            row_height=row_height,
            throttle_ms=throttle_ms,
            close_on_done=close_on_done,
            status=status,
            stats=stats,
            last_cursor=last_cursor,
            error=error,
            className=className,
            style=style,
            theme=theme,
            color_scheme=color_scheme,
        )

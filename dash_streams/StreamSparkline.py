"""Python wrapper for the StreamSparkline React component."""

from __future__ import annotations

from typing import Any, Dict, Optional

from dash.development.base_component import Component


class StreamSparkline(Component):
    _namespace = "dash_streams"
    _type = "StreamSparkline"
    _valid_wildcard_attributes = []
    _prop_names = [
        "id",
        "url",
        "max_points",
        "height",
        "width",
        "throttle_ms",
        "status",
        "stats",
        "className",
        "style",
        "theme",
        "color_scheme",
    ]

    def __init__(
        self,
        id: str,
        url: str,
        max_points: int = 500,
        height: int = 160,
        width: int = 640,
        throttle_ms: int = 500,
        status: Optional[str] = None,
        stats: Optional[Dict[str, Any]] = None,
        className: Optional[str] = None,
        style: Optional[Dict[str, Any]] = None,
        theme: Optional[Dict[str, Any]] = None,
        color_scheme: str = "auto",
    ) -> None:
        if color_scheme not in {"auto", "light", "dark"}:
            raise ValueError("color_scheme must be 'auto', 'light', or 'dark'")
        if max_points <= 0:
            raise ValueError("max_points must be greater than zero")
        super().__init__(
            id=id,
            url=url,
            max_points=max_points,
            height=height,
            width=width,
            throttle_ms=throttle_ms,
            status=status,
            stats=stats,
            className=className,
            style=style,
            theme=theme,
            color_scheme=color_scheme,
        )

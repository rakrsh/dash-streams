"""Python wrapper for browser download descriptors."""

from __future__ import annotations

from typing import Any, Dict, Optional

from dash.development.base_component import Component

from .download import validate_download_descriptor


class FileDownload(Component):
    _namespace = "dash_streams"
    _type = "FileDownload"
    _valid_wildcard_attributes = []
    _prop_names = [
        "id",
        "download",
        "mode",
        "abort_count",
        "progress_throttle_ms",
        "status",
        "progress_bytes",
        "total_bytes",
        "speed_bps",
        "effective_mode",
        "error",
        "className",
        "style",
        "theme",
        "color_scheme",
    ]

    def __init__(
        self,
        id: str,
        download: Optional[Dict[str, Any]] = None,
        mode: str = "auto",
        abort_count: int = 0,
        progress_throttle_ms: int = 200,
        status: Optional[str] = None,
        progress_bytes: Optional[int] = None,
        total_bytes: Optional[int] = None,
        speed_bps: Optional[float] = None,
        effective_mode: Optional[str] = None,
        error: Optional[str] = None,
        className: Optional[str] = None,
        style: Optional[Dict[str, Any]] = None,
        theme: Optional[Dict[str, Any]] = None,
        color_scheme: str = "auto",
    ) -> None:
        if color_scheme not in {"auto", "light", "dark"}:
            raise ValueError("color_scheme must be 'auto', 'light', or 'dark'")
        if mode not in {"auto", "stream", "native"}:
            raise ValueError("mode must be auto, stream, or native")
        if abort_count < 0:
            raise ValueError("abort_count cannot be negative")
        if progress_throttle_ms <= 0:
            raise ValueError("progress_throttle_ms must be positive")
        if download is not None:
            download = validate_download_descriptor(download)

        super().__init__(
            id=id,
            download=download,
            mode=mode,
            abort_count=abort_count,
            progress_throttle_ms=progress_throttle_ms,
            status=status,
            progress_bytes=progress_bytes,
            total_bytes=total_bytes,
            speed_bps=speed_bps,
            effective_mode=effective_mode,
            error=error,
            className=className,
            style=style,
            theme=theme,
            color_scheme=color_scheme,
        )

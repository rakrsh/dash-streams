"""Helpers for integrating small dash-downloader descriptors."""

from __future__ import annotations

from typing import Any, Mapping


def validate_download_descriptor(descriptor: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize a dash-downloader descriptor."""
    url = descriptor.get("url")
    filename = descriptor.get("filename")
    request_id = descriptor.get("request_id")
    if not isinstance(url, str) or not url:
        raise ValueError("download descriptor url must be a non-empty string")
    if not isinstance(filename, str) or not filename:
        raise ValueError("download descriptor filename must be a non-empty string")
    if not isinstance(request_id, str) or not request_id:
        raise ValueError("download descriptor request_id must be a non-empty string")

    size_bytes = descriptor.get("size_bytes")
    if size_bytes is not None:
        if isinstance(size_bytes, bool) or not isinstance(size_bytes, int) or size_bytes < 0:
            raise ValueError("download descriptor size_bytes must be a non-negative integer")

    mode = descriptor.get("mode")
    if mode is not None and mode not in {"auto", "stream", "native"}:
        raise ValueError("download descriptor mode must be auto, stream, or native")

    normalized = dict(descriptor)
    normalized["url"] = url
    normalized["filename"] = filename
    normalized["request_id"] = request_id
    if size_bytes is not None:
        normalized["size_bytes"] = size_bytes
    if mode is not None:
        normalized["mode"] = mode
    return normalized

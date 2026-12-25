"""Framework-agnostic Server-Sent Events (SSE) formatting and cursor helpers."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Mapping, Optional


@dataclass(frozen=True)
class SseEvent:
    """Represents a single Server-Sent Event frame."""

    data: Any
    event: Optional[str] = None
    id: Optional[str] = None
    retry_ms: Optional[int] = None


def format_sse(event: SseEvent) -> str:
    """Serialize an ``SseEvent`` into a spec-compliant SSE wire frame."""
    lines: list[str] = []
    if event.id is not None:
        lines.append(f"id: {event.id}")
    if event.event is not None:
        lines.append(f"event: {event.event}")
    if event.retry_ms is not None:
        lines.append(f"retry: {event.retry_ms}")

    payload = (
        event.data
        if isinstance(event.data, str)
        else json.dumps(event.data, separators=(",", ":"), ensure_ascii=False)
    )
    for line in payload.splitlines() or [""]:
        lines.append(f"data: {line}")

    return "\n".join(lines) + "\n\n"


def format_heartbeat(comment: str = "keepalive") -> str:
    """Return an SSE comment frame used to keep proxies/connections alive."""
    return f": {comment}\n\n"


def parse_last_event_id(
    headers: Mapping[str, str],
    query_params: Optional[Mapping[str, str]] = None,
) -> Optional[str]:
    """Extract a resume cursor from ``Last-Event-ID`` header or fallback query param."""
    for key, value in headers.items():
        if key.lower() == "last-event-id" and value.strip():
            return value.strip()
    if query_params:
        cursor = query_params.get("cursor") or query_params.get("last_event_id")
        if cursor and cursor.strip():
            return cursor.strip()
    return None

"""Smoke-test a running dash-streams container."""

from __future__ import annotations

import sys
import urllib.request


def fetch(url: str, timeout: float = 5.0) -> tuple[int, dict[str, str], bytes]:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.status, dict(response.headers.items()), response.read()


def main() -> None:
    base = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8055"

    status, headers, body = fetch(f"{base}/health")
    if status != 200 or b'"status":"ok"' not in body.replace(b" ", b""):
        raise SystemExit("health endpoint failed")

    status, headers, body = fetch(f"{base}/")
    if status != 200 or b"Weather Telemetry Observatory" not in body:
        raise SystemExit("home page or static layout failed")

    status, headers, body = fetch(f"{base}/assets/theme.css")
    if status != 200 or b"--bg-canvas" not in body:
        raise SystemExit("static asset failed")

    status, headers, body = fetch(
        f"{base}/stream/weather?station=pune&mode=disconnect",
        timeout=10,
    )
    content_type = headers.get("Content-Type", "")
    if status != 200 or "text/event-stream" not in content_type:
        raise SystemExit("SSE endpoint failed")
    if b"id: 1" not in body:
        raise SystemExit("SSE payload did not include a resume cursor")

    print("container smoke passed")


if __name__ == "__main__":
    main()

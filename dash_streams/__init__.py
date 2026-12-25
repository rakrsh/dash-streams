"""dash-streams: General-purpose, telemetry-aware streaming for Plotly Dash."""

from .LogStream import LogStream
from .sse import SseEvent, format_heartbeat, format_sse, parse_last_event_id

__version__ = "0.1.0"
__all__ = [
    "__version__",
    "LogStream",
    "SseEvent",
    "format_heartbeat",
    "format_sse",
    "parse_last_event_id",
]

_js_dist = [
    {
        "relative_package_path": "dash_streams.min.js",
        "external_url": None,
        "namespace": "dash_streams",
    }
]

_css_dist = []

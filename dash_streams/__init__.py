"""dash-streams: General-purpose, telemetry-aware streaming for Plotly Dash."""

from .adapters import (
    CursorRecord,
    FileTailSource,
    KafkaSource,
    NatsSource,
    RedisStreamSource,
)
from .download import validate_download_descriptor
from .FileDownload import FileDownload
from .LogStream import LogStream
from .sse import SseEvent, format_heartbeat, format_sse, parse_last_event_id
from .StreamSparkline import StreamSparkline
from .StreamTable import StreamTable

__version__ = "0.2.dev0"
__all__ = [
    "__version__",
    "LogStream",
    "SseEvent",
    "format_heartbeat",
    "format_sse",
    "parse_last_event_id",
    "CursorRecord",
    "RedisStreamSource",
    "FileTailSource",
    "KafkaSource",
    "NatsSource",
    "StreamTable",
    "StreamSparkline",
    "FileDownload",
    "validate_download_descriptor",
]

_js_dist = [
    {
        "relative_package_path": "dash_streams.min.js",
        "external_url": None,
        "namespace": "dash_streams",
    }
]

_css_dist = []

# dash-streams

Browser-side streaming components for Plotly Dash.

The MVP provides a bounded `LogStream` component backed by Fetch SSE:

```python
from dash_streams import LogStream

LogStream(
    id="logs",
    url="/stream/logs",
    format="ndjson",
    max_items=5000,
    max_bytes=10 * 1024 * 1024,
    overflow_policy="drop-oldest",
    throttle_ms=500,
)
```

Dash callbacks receive only `status`, `stats`, `last_cursor`, and `error`. Stream ingestion,
framing, ring buffering, and rendering remain in the browser.

Run the demo:

```powershell
uv run --extra dev python examples/app_sse_demo.py
```

## Integration scenarios

Run the telemetry, file streaming, and download demo:

```powershell
uv run --extra integration python examples/app_integration_demo.py
```

The demo covers OpenTelemetry SDK metrics/traces, range-aware file streaming, generated
downloads, native downloads, and `dash-downloader` descriptors. Tests cover malformed frames,
unknown and known sizes, 404/410 responses, invalid ranges, cancellation, split payloads,
OTLP resource/scopes, and retry behavior.

## Design-system compatibility

Dash-streams components accept `className`, `style`, `theme`, and `color_scheme`. They do not
require dbc, DMC, or DDK and inherit Bootstrap/Mantine/DDK CSS variables when those names exist.

Run the optional design-system demo:

```powershell
uv run --extra design-systems python examples/app_design_systems_demo.py
```

DDK is enterprise-licensed and cannot be imported or tested without a valid host environment.
The DDK example uses only standard Dash containers and `--ddk-*` CSS variables, so a licensed
host application can supply the actual DDK shell and classes.

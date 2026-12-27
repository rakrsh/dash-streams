# dash-streams

[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-Apache--2.0-green.svg)](LICENSE)
[![Sphinx docs](https://img.shields.io/badge/docs-Sphinx%20%7C%20Furo-brightgreen.svg)](https://rakrsh.github.io/dash-streams/)
[![PyPI downloads](https://img.shields.io/pypi/dm/dash-streams.svg)](https://pypi.org/project/dash-streams/)

**Browser-side streaming components for Plotly Dash.**

`dash-streams` keeps high-frequency ingestion, framing, ring buffering, filtering, and rendering
inside the browser runtime. Dash callbacks receive only throttled status, statistics, and cursor
updates instead of raw stream messages.

<p align="center">
  <img src="https://raw.githubusercontent.com/rakrsh/dash-streams/main/docs/_static/architecture.svg"
       alt="dash-streams architecture" width="900">
</p>

## Why dash-streams

<p align="center">
  <a href="https://raw.githubusercontent.com/rakrsh/dash-streams/main/docs/_static/weather-demo.webm">
    <img src="https://raw.githubusercontent.com/rakrsh/dash-streams/main/docs/_static/weather-demo.png"
         alt="Weather observatory live stream demo" width="900">
  </a>
</p>

- Bounded browser memory through item and byte ring-buffer limits.
- SSE, WebSocket, Fetch, and offset-polling transport adapters.
- Text, ANSI, NDJSON, CSV, raw, base64, Arrow IPC, and MessagePack codecs.
- Virtualized log rendering and live table/sparkline views.
- Throttled Dash bridge with status, stats, cursor, and error telemetry.
- Framework-neutral styling for dbc, DMC, and enterprise host themes.
- Integration support for Dash EChartsX, Dash OpenLayers, and Dash Downloader.

## Installation

```bash
python -m pip install dash-streams
```

Development environment:

```bash
uv sync --extra dev --extra integration --extra ecosystem
npm ci
npm run build
npm test
```

## Quick start

```python
from dash import Dash
from dash_streams import LogStream

app = Dash(__name__)

app.layout = LogStream(
    id="weather-log",
    url="/stream/weather",
    format="ndjson",
    max_items=5000,
    max_bytes=10 * 1024 * 1024,
    overflow_policy="drop-oldest",
    throttle_ms=500,
)

if __name__ == "__main__":
    app.run(debug=True)
```

Serve NDJSON over SSE:

```python
from flask import Response
from dash_streams import SseEvent, format_sse

@app.server.route("/stream/weather")
def stream_weather():
    def generate():
        yield format_sse(
            SseEvent(
                id="1",
                event="metric",
                data={"station": "pune", "temp_c": 31.1},
            )
        )

    return Response(generate(), mimetype="text/event-stream")
```

## Component overview

| Component | Purpose |
| --- | --- |
| `LogStream` | Virtualized SSE/stream log viewer |
| `StreamTable` | Live NDJSON/CSV row table |
| `StreamSparkline` | Bounded rolling metric canvas |
| `FileDownload` | Browser download descriptor lifecycle |
| `StreamStats` | Received, dropped, parse, byte, and buffer counters |

## Ecosystem examples

- [Weather observatory](examples/app.py)
- [SSE fault bench](examples/app_streams_demo.py)
- [Downloader bench](examples/app_downloader_demo.py)
- [EChartsX bench](examples/app_echartsx_demo.py)
- [OpenLayers bench](examples/app_openlayers_demo.py)
- [Design-system demo](examples/app_design_systems_demo.py)
- [Full integration demo](examples/app_integration_demo.py)

Run the weather suite:

```bash
$env:WEATHER_PORT = "8055"
uv run --extra ecosystem python examples/app.py
```

## Container deployment

Build and run the Linux weather observatory with two Gunicorn workers:

```bash
docker build -t dash-streams:local .
docker run --rm -p 8055:8055 dash-streams:local
```

Or use Compose:

```bash
docker compose up --build
```

Container endpoints:

- `http://localhost:8055/` — weather observatory
- `http://localhost:8055/health` — liveness probe
- `http://localhost:8055/stream/weather?mode=disconnect` — SSE smoke stream

## Theme integration

All visual components accept `className`, `style`, `theme`, and `color_scheme`.
The package uses CSS variables such as `--dash-streams-background`,
`--dash-streams-foreground`, `--dash-streams-border`, and `--dash-streams-accent`.

Bootstrap, Mantine, and enterprise host themes can supply matching variables:

```css
:root {
  --bs-primary: #2563eb;
  --mantine-primary-color-filled: #5965f2;
  --ddk-accent: #7c83ff;
}
```

## Documentation

Full documentation is published at
<https://rakrsh.github.io/dash-streams/latest/>.

Development documentation is at
<https://rakrsh.github.io/dash-streams/dev/>.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the development environment, test matrix,
documentation workflow, Conventional Commits, and pull request checklist.

## License

Apache-2.0. See [LICENSE](LICENSE).

MIT is also permissive, but Apache-2.0 adds an explicit patent grant and patent
termination terms. Apache-2.0 is the project’s established license and avoids
dependency/license ambiguity for Dash ecosystem integrations.

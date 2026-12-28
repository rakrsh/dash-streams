# AeroScope Engineering Streaming Workflow

The AeroScope engineering telemetry workflow is a deployment-oriented Dash application that compares
three ways to deliver live data:

1. HTTP polling and normal callbacks
2. Incremental application state
3. Browser-side SSE ingestion with a bounded ring buffer

The workflow also includes an interactive 3D geospatial surface and a production deployment
checklist. It uses deterministic synthetic data, so it does not require an external API or broker.

## Themes

The top-bar theme dropdown provides five fluid visual palettes:

- Midnight Cyan
- Aurora Violet
- Deep Ocean
- Solar Amber
- Polar Light

The selected theme is stored in browser local storage and reapplied when the page reloads.

## Workflow

### 1. Mission

The mission page establishes the domain and expected data volume. The example represents a
scientific sensor network with temperature, pressure, vibration, location, and depth measurements.

### 2. Transport

The transport page compares:

- fixed-interval polling
- incremental application updates
- server-to-browser SSE

The polling panel calls `/api/telemetry/snapshot` once per interval. The transport panel and
deployment panel explain where each approach is appropriate.

### 3. Ingestion

The ingestion page connects `LogStream` to `/stream/science?mode=burst`.

The browser receives framed NDJSON telemetry and performs:

- transport framing
- NDJSON decoding
- bounded item and byte storage
- drop-oldest overflow
- virtualized rendering
- throttled Dash status updates

Raw frames do not need to enter Dash callback JSON.

### 4. 3D Science

The 3D page displays:

- an 18×18 synthetic terrain surface
- four sensor or borehole locations
- longitude, latitude, and depth axes
- interactive zoom, pan, orbit, and reset controls

The model is suitable for GIS, geoscience, subsea, atmospheric, and scientific-engineering
applications.

### 5. Deployment

The final page provides the container command, health probe, worker baseline, buffer policy, and
proxy requirements.

## Run Locally

```powershell
$env:DASH_STREAMS_DEMO = "comparison"
uv run --extra dev python examples/app_streaming_comparison_demo.py
```

Open:

- `http://127.0.0.1:8050/`
- `http://127.0.0.1:8050/transport`
- `http://127.0.0.1:8050/ingestion`
- `http://127.0.0.1:8050/geospatial`
- `http://127.0.0.1:8050/deployment`

## Run with Docker

```powershell
$env:DASH_STREAMS_DEMO = "comparison"
docker compose up --build
```

Open `http://127.0.0.1:8055`.

The container entry point reads `DASH_STREAMS_DEMO`:

- `weather` selects the existing weather observatory
- `comparison` or `aeroscope` selects the AeroScope scientific workflow

## Health and API Routes

- `/health` — service health and `dash-streams` availability
- `/api/telemetry/snapshot` — polling snapshot
- `/stream/science` — synthetic SSE telemetry

The SSE stream accepts:

- `mode=normal` — paced telemetry
- `mode=burst` — 5,000-frame stress mode
- `cursor=<n>` — explicit resume cursor

## Production Notes

- Run Gunicorn or a WSGI/ASGI server with the environment variable set.
- Disable proxy buffering for SSE responses.
- Preserve `Last-Event-ID` on reconnect or use an offset-aware source.
- Use Redis Streams, Kafka, or NATS for durable cross-worker stream state.
- Keep bearer credentials in transport headers, not stream URLs.
- Render log content as escaped text or sanitized ANSI content.
- Keep raw high-frequency frames out of Dash callback props.

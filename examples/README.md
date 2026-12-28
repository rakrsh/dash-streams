# Dash Weather Telemetry Suite

The weather observatory combines Open-Meteo data with:

- dash-openlayers for stations and edge-case GeoJSON
- dash-echartsx for weather, NumPy, and edge chart modes
- dash-downloader for local and streamed export routes
- dash-streams for live SSE telemetry

## Run

```powershell
$env:WEATHER_PORT = "8055"
uv run --extra ecosystem python examples/app.py
```

## Public streaming comparison demo

Run the synthetic side-by-side comparison locally:

```powershell
uv run --extra dev python examples/app_streaming_comparison_demo.py
```

This demo compares normal callback polling, a Dash 4.5 streaming callback, and browser-side
`dash-streams` SSE ingestion without requiring an external data service.

## Test

```powershell
uv run python -m pytest -q tests/test_weather_app.py examples/tests/test_weather_suite.py
uv run npx playwright test tests/e2e/integration.spec.ts -g "weather observatory"
```

The app uses live Open-Meteo data when available and a deterministic in-process synthetic
fallback when the API is unreachable.

## AeroScope scientific engineering workflow

The [AeroScope workflow documentation](../docs/aeroscope-engineering-workflow.md) describes the
five-step aerospace and GIS demonstration. It covers simulation parameters, browser ingestion,
3D telemetry, deployment, health checks, and proxy requirements.

## Scientific AeroScope comparison workflow

The comparison platform is a five-step, deployment-ready experience covering transport,
ingestion, 3D geospatial telemetry, and production operations:

1. Mission overview
2. Polling, callback, and browser transport models
3. Ring-buffered browser ingestion
4. Interactive 3D scientific surface
5. Container and proxy deployment

Run it locally:

```powershell
$env:DASH_STREAMS_DEMO = "comparison"
uv run --extra dev python examples/app_streaming_comparison_demo.py
```

Run the container with this workflow:

```powershell
$env:DASH_STREAMS_DEMO = "comparison"
docker compose up --build
```

Open `http://127.0.0.1:8055`. The WSGI entry point reads `DASH_STREAMS_DEMO`; use
`comparison` or `aeroscope` for the AeroScope workflow, or `weather` for the weather observatory.

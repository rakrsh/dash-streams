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

## Test

```powershell
uv run python -m pytest -q tests/test_weather_app.py examples/tests/test_weather_suite.py
uv run npx playwright test tests/e2e/integration.spec.ts -g "weather observatory"
```

The app uses live Open-Meteo data when available and a deterministic in-process synthetic
fallback when the API is unreachable.

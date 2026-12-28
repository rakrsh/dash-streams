# Aero-FinTech Digital Thread Workbench

A production-oriented, five-step Dash application for UHAR morphing aircraft design,
simulation, route logistics, fleet economics, and executive governance.

## Run locally

```powershell
uv run --extra dev --extra ecosystem --extra server python examples/aero_fintech_workbench/app.py
```

Open `http://127.0.0.1:8056`.

## Workflow

1. `/geometry` — parametric wing geometry, CAD upload, gate check, and structural chart
2. `/simulation` — Mach/altitude controls, contamination, GLA, residual stream, drag polar,
   and flutter heatmap
3. `/route` — airport selection, waypoint rerouting, weather layers, and route metrics
4. `/finance` — fleet order, CAPEX, WACC, fuel/carbon ranges, custom cost lines, Monte Carlo,
   waterfall, and NPV distribution
5. `/deliver` or `/audit` — candidate snapshots, radar, lineage, sign-off gates, and JSON export

## Routes

- `/health` — service health
- `/stream/aero-solver` — synthetic solver telemetry
- `/stream/market` — synthetic Monte Carlo convergence

## Production

Use the WSGI application:

```powershell
uv run gunicorn --workers 2 --bind 0.0.0.0:8056 examples.aero_fintech_workbench.wsgi:application
```

The app uses session storage and deterministic synthetic engines. It has no external API or broker
dependency and is safe to run behind Gunicorn in a container.

## Financial model scope

The Monte Carlo panel is an illustrative screening model, not a valuation or investment
advice engine. It currently uses independent synthetic samples and simplified cash-flow
assumptions. It does not implement a discounted 15-year cash-flow schedule, correlated
stochastic processes, or an audited accounting model. Replace `generators.py` and the finance
callback with a validated time-series, WACC, and cash-flow model before decision use.

## Docker

```powershell
docker compose -f examples/aero_fintech_workbench/docker-compose.yml up --build
```

Open `http://127.0.0.1:8056/health` for the health probe and
`http://127.0.0.1:8056/` for the workbench.

## Plotly Cloud

Plotly Cloud can publish a Dash app directory from the cloud UI or the Plotly Cloud CLI.
From this directory:

```powershell
pip install "dash[cloud]"
plotly user login
plotly app publish --name aero-fintech-digital-thread
```

For a manual upload, select `app.py` as the main file and upload `requirements.txt`,
`generators.py`, `assets/`, and the complete app package directory.

Plotly Cloud provisions the production server. Do not require a `Procfile` or expose a custom
server object for a basic publication. The app already exposes `/health` and streaming routes.

## State and stale propagation

The session Store contains:

- `step1_cad`
- `step2_sim`
- `step3_gis`
- `step4_fin`
- SHA-256 payload hashes
- downstream stale flags
- candidate snapshots

Changing geometry recalculates the geometry payload hash and marks simulation, route,
fleet economics, and audit state stale. The application exposes this as a reusable banner.

## Synthetic data contract

The app runs standalone by default:

- Wing geometry is generated from span, aspect ratio, sweep, taper, and hinge station.
- Aerodynamics uses a deterministic surrogate for clean and contaminated L/D.
- Flutter margins are derived from span, contamination, and GLA mode.
- Routes use airport coordinates and synthetic great-circle fuel logic.
- Fleet finance uses 5,000 independent illustrative synthetic Monte Carlo paths.

Replace `generators.py` and the stream routes with production solvers or data services without
changing the state schema or page-level callback contracts.

## Ecosystem and extensibility

| Library | Integration |
|---|---|
| `dash-streams` | Solver residual and Monte Carlo percentile streams |
| `dash-openlayers` | Route map, airport points, vector route, and CAT polygons |
| `dash-echartsx` | Mission-profile and scientific chart surfaces |
| `dash-downloader` | Native downloadable dossier lifecycle |
| `dcc.Upload` | Built-in CAD/airfoil upload fallback |

`dash-fileuploader` is not assumed to be installed. The geometry page uses `dcc.Upload` today.
An adapter can replace that component once `dash-fileuploader` exposes the selected package API.

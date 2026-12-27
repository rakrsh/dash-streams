# Core Dash Streaming and `dash-streams`: A Decision Guide

**Audience:** Dash application and platform leaders
**Subject:** How the latest Core Dash streaming capabilities compare with `dash-streams`
**Current through:** December 27, 2026

## Executive Summary

Dash now provides two complementary server-push mechanisms:

- **Streaming callbacks**, introduced in Dash 4.5, let Python async generators yield incremental
  callback results over HTTP or WebSocket.
- **WebSocket callbacks**, introduced in Dash 4.2, let FastAPI or Quart callbacks continuously
  push component updates, read browser state, and run persistent sessions.

`dash-streams` is a browser-side streaming component library built for a different problem:

> When the browser receives a continuous high-volume stream, keep ingestion, framing, decoding,
> bounded buffering, filtering, and rendering in JavaScript/TypeScript. Send only throttled status,
> statistics, and cursor telemetry through Dash callbacks.

The approaches are complementary:

- Core Dash streaming callbacks answer **how Python incrementally produces or pushes application
  results**.
- FastAPI/Quart answer **how custom async APIs and WebSocket or SSE endpoints are hosted**.
- `dash-streams` answers **how the browser safely processes and renders a continuous, high-volume
  stream**.

For a high-volume log, telemetry, or market-data application, the recommended architecture is
usually:

```text
External source or data system
        |
        | Kafka, Redis, REST, WebSocket, or other integration
        v
FastAPI, Quart, or an existing backend
        |
        | SSE or WebSocket
        v
dash-streams browser component
        |
        | throttled status, statistics, and cursor
        v
ordinary Dash callbacks for actions and application state
```

## Current Core Dash Capabilities

### Normal Dash callbacks

Normal callbacks run in response to a browser input. The callback finishes and the complete output
is returned once.

They are the best choice for:

- User-triggered queries
- Low-frequency refreshes
- Dropdown, button, filter, and form interactions
- Read-modify-write application workflows

They remain appropriate for polling small, slowly changing data sources.

`dcc.Interval` is useful when the application wants to pull updated data every few seconds or
minutes. Dash documentation recommends its server-push WebSocket alternative for
higher-frequency, continuous updates.

Example:

```python
@callback(
    Output("weather", "children"),
    Input("station", "value"),
)
def load_weather(station):
    return fetch_station_weather(station)
```

### Streaming callbacks

Dash 4.5 introduced streaming callbacks: an `async def` callback containing `yield` sends each
yielded value to the browser as it is produced.

They are the best choice for:

- LLM token generation
- Generated report progress
- Long-running pipelines with intermediate states
- Large answers assembled incrementally
- Append-only text or nested component updates using `Patch`

Example:

```python
@callback(
    Output("status", "children"),
    Input("start-report", "n_clicks"),
    prevent_initial_call=True,
)
async def build_report(n_clicks):
    yield "Fetching data..."
    await asyncio.sleep(1)
    yield "Transforming data..."
    await asyncio.sleep(1)
    yield "Report complete"
```

The callback must be an async generator. It may send NDJSON over HTTP or share the app's WebSocket
connection when WebSocket callbacks are active. HTTP streams use shared storage for multiplexing
and resumed delivery.

Streaming callbacks are designed around application results produced one piece at a time. An
output downstream of every yielded frame can execute on every frame, so expensive downstream
callbacks should be separated from the intermediate stream.

Official reference:
[Streaming callbacks](https://dash.plotly.com/streaming-callbacks)

### WebSocket callbacks

Dash 4.2 introduced WebSocket callbacks for FastAPI and Quart applications.

They provide:

- Persistent server-to-browser updates
- `set_props()` for updates during callback execution
- `get_prop()` for reading current browser state
- `Patch()` for incremental component updates
- Persistent callbacks that run for the life of a browser session
- Forwarding to an external WebSocket service

Example:

```python
@callback(persistent=True)
async def stream_price():
    ws = ctx.websocket
    while not ws.is_shutdown:
        price = get_latest_price("AAPL")
        set_props("live-price", {"children": f"${price:.2f}"})
        await asyncio.sleep(1)
```

They are a good fit for:

- Live KPI or price updates
- Browser-controlled simulations
- Countdown or progress sessions
- Interactive tools that need server state and browser state
- Small to moderate application event streams

They also require an async callback and appropriate deployment support. Uvicorn must include
WebSocket support, and self-managed deployments must permit persistent WebSocket connections.

Official reference:
[WebSocket callbacks](https://dash.plotly.com/websocket-callbacks)

### FastAPI and Quart backends

Dash can use Flask, FastAPI, or Quart as its server. Flask remains the default and simplest option.
FastAPI and Quart add async server capabilities, custom SSE or WebSocket endpoints, and
integration with their respective ecosystems.

FastAPI is especially useful when the Dash app is one part of a broader service:

- REST APIs
- Authentication and authorization
- Custom SSE endpoints
- Custom WebSocket endpoints
- Background tasks
- API documentation
- Integration with OpenAPI-based systems

A FastAPI backend does not inherently solve browser-side stream buffering or rendering. It provides
the server boundary and transport endpoints.

Official reference:
[Server backends](https://dash.plotly.com/server-backends)

## What `dash-streams` Adds

`dash-streams` is a browser-side Dash component library for sustained, high-frequency streams.

It provides:

- SSE, Fetch, WebSocket, and offset-polling transports
- Text, ANSI, NDJSON, CSV, raw/binary, base64, Arrow IPC, and MessagePack codecs
- Item- and byte-bounded ring buffers
- `drop-oldest`, `sample`, and `pause-upstream` overflow policies
- Virtualized log and table rendering
- Rolling sparklines
- Fragmented-frame handling
- Resume cursors and reconnect behavior
- Throttled Dash telemetry

Example:

```python
from dash_streams import LogStream

stream = LogStream(
    id="service-log",
    url="/stream/logs",
    format="ndjson",
    max_items=5000,
    max_bytes=10 * 1024 * 1024,
    overflow_policy="drop-oldest",
)
```

Dash can monitor status and telemetry without receiving raw log lines:

```python
@callback(
    Output("stream-status", "children"),
    Input("service-log", "status"),
    Input("service-log", "stats"),
    Input("service-log", "last_cursor"),
)
def show_status(status, stats, last_cursor):
    return f"{status}: {stats} at cursor {last_cursor}"
```

Raw events remain in the browser transport and ring buffer. This is intended to prevent the Dash
callback and browser DOM hot paths from receiving every message.

## Direct Comparison

| Dimension | Normal Dash callback | Dash streaming callback | Dash WebSocket callback | `dash-streams` |
|---|---|---|---|---|
| Primary direction | User request to server | Server increments one callback result | Server pushes or reads UI state continuously | Browser consumes an external stream continuously |
| Python/server ownership | High | High for every yielded frame | High for loop and UI updates | Low after transport setup |
| Browser ownership | Low | Low to medium | Medium | High |
| Raw-frame processing | Python or callback data | Python async generator | Python loop or external client | TypeScript transport, codec, and ring buffer |
| Bidirectional interaction | Yes, through separate callbacks | Yes, for callback inputs and state | Yes, including live UI reads | Optional through transport control frames |
| Incremental update mechanism | Normal callback return | `yield` and `Patch` | `set_props`, `Patch`, and `get_prop` | Component-native buffer and virtualized view |
| Typical update volume | Low to moderate | Moderate or long-running work | Moderate, application-controlled | High-frequency and sustained |
| Browser memory control | Developer-defined | Developer-defined | Developer-defined | Bounded item and byte limits |
| Built-in overflow policies | Not applicable | Developer-defined | Developer-defined | Drop oldest, sampling, or upstream pause |
| Built-in fragmentation and resume | Not applicable | Callback transport multiplexing | Callback transport handling | SSE cursors, WebSocket reconnect, and cursor restoration |
| Specialized log/table/sparkline views | No | No | No | Yes |
| Required backend | Flask or another supported backend | Any supported backend; WebSocket benefits from FastAPI/Quart | FastAPI or Quart | Any endpoint-compatible backend |
| Best signal | “Update after an application action” | “This one result is being produced incrementally” | “Dash should maintain a live application session” | “The browser should ingest and render a stream” |

## Live Repository Examples

The repository includes two useful demonstrations.

### Transport, backpressure, and fault-injection bench

The [streaming demo](../examples/app_streams_demo.py) exposes:

- `/stream/logs`: roughly 200 resumable NDJSON events
- `/stream/firehose`: 5,000 events sent as fast as the server allows
- `/stream/malformed`: valid frames, malformed JSON, and heartbeat frames
- `/stream/disconnect`: an intentional interruption for reconnect and cursor testing

It is useful for demonstrating:

- Ring-buffer limits
- Drop-oldest, sampling, and pause behavior
- Malformed-frame quarantine
- Cursor resume
- Backoff and reconnection
- Virtualized display under burst load

Run the app with:

```powershell
uv run --extra dev python examples/app_streams_demo.py
```

Then open `http://127.0.0.1:8054`.

### Weather telemetry observatory

The [weather observatory](../examples/app.py) combines live weather telemetry with Dash charts,
OpenLayers, EChartsX, and file downloads.

Run it with:

```powershell
$env:WEATHER_PORT = "8055"
uv run --extra ecosystem python examples/app.py
```

Then open `http://127.0.0.1:8055`.

## Recommended Use Cases

### Use a normal Dash callback

Choose this for:

- A table refreshed after a user chooses a date range
- A forecast generated when a station changes
- A report downloaded after a button click
- A dashboard refreshed every minute or several seconds

It is the simplest model when user actions or an application result initiate the update.

### Use a Dash streaming callback

Choose this for:

- A model returning text token by token
- A pipeline publishing “loading,” “processing,” and “done” states
- A large result assembled incrementally
- A callback that needs to yield progress and partial output to one UI session

Do not use it merely to forward every event from an independent upstream stream. An upstream
fan-out stream can have much higher volume and a longer lifetime than a callback-generated result.

### Use a Dash WebSocket callback

Choose this for:

- A live KPI updated by a persistent server task
- A simulation that pushes frames at a fixed rate
- A user-specific live session
- Browser state that must be read during execution
- A WebSocket gateway that forwards selected application events

Use FastAPI or Quart as the backend. For an external upstream WebSocket, Dash's callback can act as
a client and forward selected values to the browser.

### Use `dash-streams`

Choose this for:

- Application or infrastructure log viewing
- OpenTelemetry-style telemetry
- Live NDJSON or CSV data
- WebSocket, SSE, or polling feeds with frequent frames
- Live tables and rolling sparklines
- Streams that require bounded memory or overflow handling
- Browser-side framing, parsing, filtering, and virtualized rendering

## A Simple Decision Rule

Ask three questions:

1. **Does the Dash callback generate the result?**
   Use a Dash streaming callback.

2. **Does Dash need to maintain an interactive live session or read browser state continuously?**
   Use Dash WebSocket callbacks with FastAPI or Quart.

3. **Does the browser need to absorb a sustained stream and keep only a bounded recent view?**
   Use `dash-streams`, optionally with a FastAPI or custom backend that exposes the transport.

In the third case, `dash-streams` is not the source of truth for the stream. The source remains Kafka,
Redis, a database, an API, a WebSocket service, or another data system.

## Architectural Boundary

`dash-streams` follows this rule:

> Never push raw high-frequency stream messages into Dash callbacks.

The expected boundary is:

- Transport ingress belongs in the browser.
- Framing and codec work belong in the browser.
- Ring buffering and overflow policy belong in the browser.
- Rendering belongs in the browser.
- Status, statistics, and cursor updates may cross the Dash callback boundary.

This keeps callback JSON payloads and Python callback execution out of the hot ingestion path.

## Suggested Positioning Language

**For Dash users:**

> Dash streaming callbacks and WebSocket callbacks make it easy to produce and push application
> updates incrementally in Python. `dash-streams` complements them by moving sustained, high-volume
> stream ingestion and rendering into the browser component runtime.

**For platform owners:**

> Use Core Dash for callback, session, and application-state streaming. Use FastAPI or Quart for
> custom transport APIs. Use `dash-streams` when the browser needs bounded buffering and
> specialized rendering for continuous, high-volume data.

**For technical buyers:**

> `dash-streams` does not replace Dash streaming callbacks or WebSockets. It is a browser-side
> streaming data component that keeps raw frames outside the Dash callback serialization path.

## Official References

- [Streaming callbacks](https://dash.plotly.com/streaming-callbacks)
- [WebSocket callbacks](https://dash.plotly.com/websocket-callbacks)
- [Server backends](https://dash.plotly.com/server-backends)
- [Live updating components](https://dash.plotly.com/live-updates)
- [Partial property updates](https://dash.plotly.com/partial-properties)
- [What's new in Dash 4](https://dash.plotly.com/whats-new-in-dash-4)

## Repository References

- [Project README](../README.md)
- [Architecture documentation](architecture.rst)
- [Transport documentation](transports.rst)
- [Streaming demo](../examples/app_streams_demo.py)
- [Weather observatory](../examples/app.py)

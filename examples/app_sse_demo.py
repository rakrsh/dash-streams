"""Minimal Flask/Dash SSE producer example for dash-streams."""

import time

from dash import Dash, Input, Output, callback, html
from flask import Response, stream_with_context

from dash_streams import LogStream, SseEvent, format_sse

app = Dash(__name__)
server = app.server


@server.route("/stream/logs")
def stream_logs() -> Response:
    def generate():
        for i in range(1, 200):
            yield format_sse(
                SseEvent(
                    id=str(i),
                    event="log",
                    data={
                        "ts": int(time.time() * 1000),
                        "kind": "log",
                        "severity": "INFO",
                        "msg": f"tick {i}",
                    },
                )
            )
            time.sleep(0.25)

    return Response(stream_with_context(generate()), mimetype="text/event-stream")


app.layout = html.Div(
    [
        html.H3("dash-streams demo"),
        LogStream(
            id="logs",
            url="/stream/logs",
            format="ndjson",
            max_items=5000,
            max_bytes=10 * 1024 * 1024,
            overflow_policy="drop-oldest",
            height="400px",
        ),
        html.Pre(id="stream-status"),
    ]
)


@callback(
    Output("stream-status", "children"),
    Input("logs", "status"),
    Input("logs", "stats"),
    Input("logs", "last_cursor"),
)
def show_stream_state(status, stats, last_cursor):
    return f"status={status}\nstats={stats}\ncursor={last_cursor}"


if __name__ == "__main__":
    app.run(debug=True)

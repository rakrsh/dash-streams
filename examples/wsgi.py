"""WSGI entry point for container and production servers."""

import os

demo = os.environ.get("DASH_STREAMS_DEMO", "weather").lower()

if demo in {"aero-fintech", "fintech"}:
    from examples.aero_fintech_workbench.app import app
elif demo in {"comparison", "aeroscope"}:
    from examples.app_streaming_comparison_demo import app
else:
    from examples.app import app

application = app.server

"""Production WSGI entry point for Aero-FinTech Workbench."""

from .app import app

application = app.server

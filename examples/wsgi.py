"""WSGI entry point for container and production servers."""

from examples.app import app

application = app.server

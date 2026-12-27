"""Repository tests for container packaging and multi-worker defaults."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_dockerfile_defaults_to_two_gunicorn_workers() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "gunicorn" in dockerfile
    assert '"--workers", "2"' in dockerfile
    assert "examples.wsgi:application" in dockerfile
    assert "/health" in dockerfile
    assert "EXPOSE 8055" in dockerfile


def test_compose_maps_weather_port() -> None:
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "8055:8055" in compose
    assert "dockerfile: Dockerfile" in compose


def test_container_smoke_checks_health_static_and_sse() -> None:
    smoke = (ROOT / "scripts/container_smoke.py").read_text(encoding="utf-8")
    assert "/health" in smoke
    assert "/assets/theme.css" in smoke
    assert "/stream/weather" in smoke


def test_ci_verifies_workers_without_external_ps() -> None:
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "/proc/[0-9]*/comm" in ci
    assert "workers >= 2" in ci


def test_wsgi_entrypoint_exposes_flask_application() -> None:
    from examples.wsgi import application

    assert application is not None

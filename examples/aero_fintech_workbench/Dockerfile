FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DASH_STREAMS_DEMO=aero-fintech

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.7.21 /uv /usr/local/bin/uv

COPY pyproject.toml uv.lock README.md LICENSE /app/
COPY dash_streams /app/dash_streams
COPY examples/aero_fintech_workbench /app/examples/aero_fintech_workbench

RUN uv sync --frozen --extra ecosystem --extra server --no-dev

EXPOSE 8056

HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 \
    CMD uv run python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8056/health', timeout=2).status)"

CMD ["uv", "run", "gunicorn", "--workers", "2", "--bind", "0.0.0.0:8056", "--access-logfile", "-", "--error-logfile", "-", "--timeout", "120", "examples.aero_fintech_workbench.wsgi:application"]

# Contributing to dash-streams

Thank you for helping improve dash-streams. This guide covers local development,
testing, documentation, pull requests, and releases.

## Development setup

Prerequisites:

- Python 3.10+
- Node.js 24+
- `uv`
- npm
- Git

Create the environment:

```bash
uv sync --extra dev --extra integration --extra server --extra design-systems --extra ecosystem
npm ci
npm run build
```

Run the package in editable mode:

```bash
uv run python examples/app_sse_demo.py
```

The integration and weather demos require optional extras:

```bash
uv run --extra integration python examples/app_integration_demo.py
WEATHER_PORT=8055 uv run --extra ecosystem python examples/app.py
```

## Quality checks

Run the complete local validation:

```bash
npm run lint
npm run typecheck
npm test
npm run build
uv run ruff check .
uv run python -m pytest -q
npx playwright test
uv build
uv run sphinx-build -W -b html docs site
```

Every codec or ring-buffer change must include:

- split/chunk boundary tests;
- malformed and oversized-frame tests;
- item-overflow and byte-overflow tests;
- drop-oldest, sample, and pause-upstream behavior tests.

Every transport change must include:

- cursor/resume tests;
- heartbeat timeout tests;
- retry, backoff, and jitter bounds;
- fatal HTTP and close cleanup tests.

## Development conventions

- Apache-2.0 headers must remain consistent.
- Keep raw high-frequency stream messages in TypeScript.
- Never place raw stream payload arrays in Dash callback props.
- Use throttled `status`, `stats`, `lastCursor`, and `error` bridge updates.
- Preserve snake_case Python props and camelCase browser prop names where appropriate.
- Use Conventional Commits, for example:
  - `feat: add weather stream adapter`
  - `fix: preserve SSE cursor across reconnect`
  - `docs: add architecture screenshots`
  - `test: cover split NDJSON chunks`

## Documentation

Documentation sources are reStructuredText in `docs/`.

Build locally:

```bash
uv sync --extra docs
uv run sphinx-build -W -b html docs site
```

Production docs use Mike-style version paths:

- `dev/`: current `main`
- exact release: `0.1.0/`
- major-minor alias: `0.1/`
- `latest/`: newest release

Add screenshots to `docs/_static/` and reference them by relative path.

## Pull requests

Before opening a pull request:

1. Confirm the issue or enhancement is scoped.
2. Add focused tests.
3. Run Python and TypeScript quality checks.
4. Update API and architecture documentation.
5. Add an image or screenshot for new visual components.
6. Verify the app in Berry, Light, Dark, and Ocean themes.

Do not include credentials, secrets, API keys, or private data in fixtures or screenshots.

## Documentation assets

Use repository-relative assets for Markdown and Sphinx.

For a PyPI README, reference assets only from stable source URLs or embedded SVG/base64
assets. Relative Markdown image paths may not work on PyPI.

Preferred:

```markdown
<p align="center">
  <img src="https://raw.githubusercontent.com/rakrsh/dash-streams/main/docs/_static/architecture.svg"
       alt="dash-streams architecture" width="900">
</p>
```

For Sphinx:

```rst
.. image:: _static/architecture.svg
   :alt: dash-streams architecture
   :align: center
   :width: 100%
```

Never commit screenshots containing secrets, personal data, or private network addresses.

## Release checklist

Before a release:

1. Update `pyproject.toml` and package version.
2. Confirm the README renders on PyPI.
3. Confirm all relative documentation assets resolve.
4. Run unit, integration, browser, docs, and wheel checks.
5. Verify the `dev`, exact-version, major-minor, and `latest` docs paths.
6. Generate release notes from Conventional Commits.
7. Upload source and wheel distributions.

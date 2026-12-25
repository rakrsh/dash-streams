# Agent Instructions — `dash-streams`

- **License:** Apache-2.0. Keep headers consistent.
- **Python Tooling:** Use `uv`, `ruff` (line-length 100), and `pytest`.
- **Architecture Rule:** Never push raw high-frequency stream messages into Dash callbacks. Keep ingestion, framing, and ring buffering strictly in TypeScript (`src/lib/`), and emit only throttled `status`, `stats`, and `lastCursor` updates to Dash.
- **Testing:** Every codec and ring-buffer change must include boundary-split chunk tests and overflow-eviction tests.
- **Release:** Trunk-based development with Conventional Commits and `release-please`.

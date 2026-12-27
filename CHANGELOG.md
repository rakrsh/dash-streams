# Changelog

All notable changes to dash-streams are documented here.

This project follows [Keep a Changelog](https://keepachangelog.com/) and
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2026-12-27

### Added

- Automatic WebSocket reconnection with bounded backoff, cursor resumption, and control-frame restoration.
- Container packaging with a Linux Dockerfile, Docker Compose, `/health` endpoint, and two Gunicorn workers.
- Firehose browser coverage with bounded ring-buffer metrics and stream-pane layout checks.
- Isolated multi-app SSE resume coverage for independent `Last-Event-ID` cursors.
- Container health, static asset, SSE, and worker-count smoke coverage in CI.
- Feature-focused GitHub release notes generated from the changelog.

### Changed

- SSE transport now emits complete frames instead of raw partial `data:` lines.
- Stream scroll controls distinguish `closed`, `following`, and `paused` states.
- Documentation version dropdown now exposes canonical releases and no duplicate aliases.
- Development documentation is published alongside exact, major-minor, latest, and dev versions.

### Fixed

- Preserved SSE cursors across reconnect retries.
- Prevented closed streams from showing live-follow scroll behavior.
- Aligned Dash dropdown geometry and theme contrast across the weather observatory.
- Removed stale `main/` documentation deployments and corrected version-switcher asset paths.

## [0.1.0] - 2026-12-26

### Added

- Browser-side Fetch SSE, WebSocket, polling, and file-stream transports.
- Bounded ring buffer with item/byte limits and overflow policies.
- Log, table, sparkline, and download components.
- Text, ANSI, NDJSON, CSV, raw, base64, Arrow IPC, and MessagePack codecs.
- OpenTelemetry metric/trace adapters.
- Weather, ecosystem, design-system, and downloader demo apps.
- Theme switching, PyPI-safe README media, Sphinx docs, and typed package assets.
- CI, SAST, SCA, SBOM, docs deployment, and release workflows.

# Security policy

## Reporting a vulnerability

Report suspected vulnerabilities privately through
[GitHub Security Advisories](https://github.com/rakrsh/dash-streams/security/advisories/new).

Please include:

- affected component and version;
- reproduction steps;
- expected and actual behavior;
- impact and suggested mitigation.

Do not publish secrets or vulnerable details in public issues.

## Supported versions

Security fixes are applied to the latest release and `main`.

## Security boundaries

- Do not place bearer tokens or secrets in stream URLs.
- Use short-lived headers/tickets for authenticated Fetch or WebSocket streams.
- Render log content as escaped text or sanitized ANSI content.
- Keep raw high-frequency payloads in browser memory, not Dash callbacks.
- Use persistent shared storage or brokers for multi-worker producers.

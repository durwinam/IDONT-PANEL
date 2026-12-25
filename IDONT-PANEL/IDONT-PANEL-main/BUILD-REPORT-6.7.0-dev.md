# Build report — PasarGuardPro Panel 6.7.0-dev

## Changes
- Corrected subscription URL port selection by distinguishing request-derived origins from explicitly configured prefixes.
- Request-derived URLs can switch from the primary listener port to the active subscription listener port.
- Explicit ports in configured subscription prefixes and admin subdomains are preserved.
- Panel and Node remain separate services; Node source is bundled unchanged at 0.6.5-dev.

## Checks
- Isolated Python tests for replacing request-origin ports, preserving configured explicit ports, and adding a port to portless URLs: PASS.
- Full pytest: BLOCKED during collection because `aiosqlite` is unavailable.
- Dashboard build/typecheck: not run; available Node.js is 22.16.0 while dashboard requires >=22.18.0; Bun is unavailable.
- Go build/tests: not run; available Go is 1.23.2 while Node declares Go 1.27.3.
- Live VPS install, subscription fetch, individual config retrieval, MTProto API connectivity, WARP egress, and Telegram client tests: NOT RUN.

## Release qualification
Source-only development build. Not production-verified. Do not deploy over production without a full backup and staging validation.

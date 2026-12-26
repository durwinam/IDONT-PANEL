# IDONT Smart Diagnostics — 2026-12-18

## Implemented

- Added authenticated, on-demand `GET /api/system/diagnostics`.
- Read-only probes for database (`SELECT 1`), Node worker, scheduler worker, Xray systemd unit, NeoExit systemd unit, and host CPU/RAM/disk.
- Worker requests and systemd subprocesses have strict timeouts; subprocess arguments are passed without a shell.
- No recurring background job, service restart, configuration mutation, or outbound routing change is performed.
- Returns individual check status, measured latency/resource values, a readiness score, and actionable findings. `unknown` and `disabled` are not counted as successful checks.
- Added an IDONT Smart Diagnostics panel to System Health with explicit user-triggered execution and a clear read-only scope notice.

## Verification

- `python -m compileall -q app` passed.
- Runtime import/API tests could not run in this environment because `aiosqlite` is not installed (`ModuleNotFoundError`).
- Dashboard typecheck/build could not run because `dashboard/node_modules` is absent.
- No live Xray/NeoExit/NATS/database service was available for integration verification.
- This is not a load test and makes no 20,000-concurrent-user claim.

## Boundaries

- `install.sh` and `update.sh` were not changed.
- Diagnostics do not restart services or alter Xray configuration.
- This addition does not complete the previously listed Finance, full NeoExit routing integration, Owner Telegram management bot, MTProto public-address workflow, or notification redesign.

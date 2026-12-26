# IDONT PANEL implementation status — 2026-12-18 (continued)

## Completed in earlier passes and retained
- Host multiplier fully removed from DB model/API/UI/subscription factor path, with a legacy-column migration.
- Audit Log pagination and filters.
- Network Overview topology view inside System Health, based on the latest Node state reported to the Panel.

## Newly implemented in this pass

### Installation-wide First Login Setup
- Added authenticated `GET /api/setup/first-login` and `POST /api/setup/first-login` endpoints.
- State is persisted in the existing `settings.general` JSON document, so it is installation-wide and shared by every administrator; no new DB table or migration is required.
- `ready` permanently completes/suppresses the wizard; `guide` opens the guide; `complete` closes the guide and permanently completes it.
- Completion is one-way: subsequent attempts cannot reopen a completed wizard.
- Added a dashboard-wide first-login dialog with the agreed Node → Core → Inbound → connection test → first user/subscription checklist.
- The dialog does not block the dashboard if the endpoint is unavailable.
- Added API tests for the guide/completion flow and invalid choices.

### Documentation URL
- Replaced the old PasarGuard documentation base URL with `https://durwinam.github.io/idont-docs`.

## Still not implemented / not production-ready
- Full NeoExit lifecycle integration with Xray: installation/update management, SOCKS5 reachability validation, outbound generation, selected-inbound routing, Xray config validation, safe apply/rollback, and node-vs-master placement. The NeoExit source describes a local SOCKS5/HTTP service and an Xray config integration workflow; this must not be represented as a native Xray protocol outbound.
- Owner-only quick-management Telegram bot workflow.
- Full notification redesign/completion across Telegram, Discord, and Webhook.
- Finance module (orders, historical price snapshots, costs, charts, Excel, and strict per-account data isolation).
- Remaining MTProto representative Public Address workflow (owner-managed public address, Node-aware mapping, link/QR generation, proxy limits and audit coverage).
- Remaining subscription/client presentation changes and performance work.
- 20,000 concurrent-user load test.

## Validation
- `python -m compileall -q app tests` passed after this pass.
- Targeted Pytest could not start because `aiosqlite` is not installed in the execution environment; network access was unavailable to install it. No test pass is claimed.
- Frontend build/typecheck was not run because `dashboard/node_modules` is absent.
- `install.sh` and `update.sh` were not edited.
- No production VPS or live database was changed.

## Important
This archive is a development-progress build, not a complete release and not certified for production deployment. In particular, migration graph consistency and all frontend/backend integration tests still require validation before production use.

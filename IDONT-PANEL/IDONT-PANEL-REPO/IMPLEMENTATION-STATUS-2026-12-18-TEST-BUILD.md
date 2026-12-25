# IDONT PANEL — test build status (2026-12-18)

This is a development/test build based on the user's uploaded `IDONT-PANEL-main 5.zip` and the previously prepared `IDONT-PANEL-smart-diagnostics-build.zip` state. It is not a production release.

## New work in this build

### Finance module (first functional pass)
- Added authenticated API routes under `/api/finance` for ledger summary, unit price, sales/orders, costs, deletion, and CSV export.
- Finance data is partitioned by the authenticated admin ID. Owner does not implicitly see another account's ledger.
- Sale records snapshot the current server-side unit price at creation; clients cannot override that historical snapshot.
- Cost details and mutations are restricted to Owner/Admin roles; representatives do not receive cost rows or cost UI.
- Date-range filtering and bounded history (5,000 stored entries per category; 500 returned per request) limit payload growth.
- Added a Finance dashboard page and sidebar entry.
- Uses the existing Settings JSON store to avoid introducing another Alembic branch while this repository's migration graph is unresolved. Writes use a row lock and JSON dirty flag. This is a pragmatic test implementation, not the preferred long-term normalized ledger schema.

### MTProto public address control (first functional pass)
- Added Owner-only `PATCH /api/my-mtproto-proxies/{id}/public-address`.
- Validates public IPs as globally routable and DNS names syntactically.
- Applies the public address to the selected Node's MTProto inbound, persists it against the exact proxy row (therefore scoped by proxy + Node), invalidates subscription links, and writes an audit event.
- Returns `tg://proxy` and `https://t.me/proxy` connection URLs.
- Added an Owner-only control to the existing MTProto proxy page. Representatives cannot change the public address.

## Retained from earlier source state
- Host multiplier removal and its migration.
- First Login Setup endpoints and dashboard guide.
- Audit Log pagination/filtering and Network Overview view.
- Smart Diagnostics endpoints and System Health UI.
- Documentation URL update.
- Installer and Updater scripts remain untouched.

## Still not implemented end-to-end
- NeoExit lifecycle deployment on Nodes, SOCKS5 reachability check, Xray outbound generation, selected-inbound routing, Xray config validation/apply/rollback, and version management.
- Owner-only quick-management Telegram bot.
- Full representative MTProto model (Owner-defined default address and per-Node overrides, DNS reachability verification, complete history instrumentation). This build adds only the Owner per-proxy address override.
- Notification redesign and full delivery matrix verification. Existing Telegram/Discord/Webhook queue implementations remain in place; no claims of complete redesign.
- Remaining subscription/client presentation changes.
- Normalized Finance schema, recurring server/traffic cost schedules, paid/debt tracking, analytics charts and complete Excel workbook. Current Finance implementation is a first testable ledger pass.
- Load testing, including 20,000 concurrent sessions.

## Validation
- `python -m compileall -q app tests`: passed.
- `tsc --noEmit -p dashboard/tsconfig.json`: passed.
- `pytest -q`: blocked during collection because `aiosqlite` is absent from the execution environment (91 collection errors share this dependency failure; no test pass is claimed).
- `npm run build`: blocked because `vite` is not installed (`dashboard/node_modules` is absent).
- No production VPS, live Node, or live database was modified.

## Installation caution
Do not deploy this test ZIP over a production installation without first testing it on a disposable/staging copy and validating the database backup/restore path. The finance store uses the existing JSON settings row and is intentionally bounded; a future normalized schema should follow after the migration graph is repaired and unified.

## Follow-up implementation in this source revision

- Added `scripts/neoexit-auto.sh`. Successful fresh Panel installation invokes the official NeoExit installer; successful Panel updates invoke its official `--upgrade` flow after Panel health/version/dashboard verification.
- The helper downloads only the official upstream installer, checks the repository marker and shell syntax, and relies on the upstream installer to fetch official release binaries and verify upstream `SHA256SUMS` when present. NeoExit is not copied into this repository.
- NeoExit install/update status is written to `/var/lib/idontpanel/neoexit-install-status.json`; logs are written under `/var/log/idont-panel/operations/`. `NEOEXIT_AUTO_INSTALL=0` disables the integration. A NeoExit failure does not roll back a healthy Panel deployment.
- Important topology limitation: NeoExit is installed on the Panel host. It is not remotely installed on Node hosts because the current Node RPC protocol has no safe OS package-install capability. Remote Nodes must be configured with a reachable, firewalled SOCKS address on the Panel host.
- Updated NeoExit UI and documentation to explain automatic lifecycle management and the remote-node networking requirement.
- Added real Owner-only test delivery endpoint for Telegram, Discord, and generic webhook destinations, with test buttons in notification settings.
- Added Finance daily analytics chart, authenticated CSV export using the selected date range, and cost fields for paid amount, payment period, supplier, traffic quantity, and unit price.
- Added static contract tests for the NeoExit install/update hooks. Finance account isolation and validation are present in code but could not be exercised in this environment because `aiosqlite` is missing.

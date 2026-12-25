# IDONT PANEL — current test source status

This is a development build for staging/testing, not a production-certified release.

## Newly implemented in this pass

- Automatic NeoExit official install on successful fresh IDONT PANEL installation.
- Automatic NeoExit official upgrade after a successful IDONT PANEL update, only after Panel health/version/dashboard verification.
- Upstream NeoExit installer identity/syntax checks, non-interactive `--upgrade`, status JSON, operation logs, lock, and opt-out via `NEOEXIT_AUTO_INSTALL=0`.
- No NeoExit source/binary is vendored or modified; the official installer is downloaded from the upstream project. The upstream installer verifies `SHA256SUMS` when the upstream release provides it.
- Notification delivery test API for Telegram, Discord and generic webhook, restricted to Owner, plus dashboard test controls.
- Finance analytics chart, CSV export honoring the selected date range, and payment period/paid amount/supplier/traffic-volume/unit-price fields.
- Finance account isolation and validation code (runtime tests require the project database dependencies).

## Existing functionality retained from the source

- NeoExit-to-Xray SOCKS outbound and inbound-tag routing API/UI (requires the SOCKS service to be reachable from the Panel API).
- Owner-only Telegram `/owner` quick tools.
- Finance first-pass ledger API/UI, First Login Setup, Network Overview, Audit Log, Smart Diagnostics, and Owner MTProto per-proxy public-address override.
- Host multiplier removal.

## Explicit limitations

- NeoExit is automatically installed on the Panel host only. It is not remotely installed on Node machines. Current Node RPC has no safe remote package-management facility. Remote Nodes need a private/firewalled route to the Panel host SOCKS listener.
- NeoExit's own install script/release remains upstream-controlled; an upstream outage or incompatible release is logged as a non-fatal integration warning and does not roll back a healthy Panel deployment.
- The current Finance ledger is stored in the Settings JSON document, not a normalized high-volume accounting schema. It is suitable for functional staging tests, not high-write production accounting.
- Finance export is CSV (Excel-compatible), not a native XLSX workbook. Recurring costs are recorded as payment-period metadata; no automatic recurring billing/scheduler is added.
- MTProto public-address support remains per proxy override; representative-wide default and per-Node override workflow is not complete.
- Notification test delivery verifies configured destinations; it does not prove every notification event/role/channel combination has been exercised.
- Full subscription/client lifecycle changes and 20k concurrent-user load testing remain incomplete.

## Validation performed

- `bash -n install.sh update.sh scripts/neoexit-auto.sh`: passed.
- `python -m compileall -q app tests`: passed.
- `pytest` focused tests: see build output; full suite may be blocked by missing optional/runtime dependencies.
- Frontend build/typecheck must be run in an environment with the project's pinned dashboard dependencies installed.
- No production VPS, live database, or live Node was modified by this build.

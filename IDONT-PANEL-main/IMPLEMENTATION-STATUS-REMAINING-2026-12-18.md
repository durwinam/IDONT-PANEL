# IDONT PANEL — Remaining Work Status (2026-12-18)

This report intentionally distinguishes implemented code from unfinished work. This archive is not a production-ready release.

## Additional implementation in this pass

- Enforced the one-MTProto-proxy-per-admin rule in the create API. The endpoint locks the admin row during creation, checks for an existing proxy, and returns HTTP 409 until the existing proxy is deleted. Deleting the proxy releases the slot. This is backend enforcement, not a UI-only restriction.
- `python -m compileall -q app/routers/operator_mtproto.py` passed.

## Previously present in this working tree

- Host multiplier removal, including the model/API/UI changes and migration file.
- Installation-wide first-login setup endpoint and dashboard component.
- Network overview and audit-log dashboard changes.
- Documentation URL update.

These earlier changes have not been independently revalidated as a complete release in this pass.

## Still not complete

- NeoExit production integration: service lifecycle management, secure config generation, Xray SOCKS outbound, per-inbound routing, Xray config validation, rollback, and UI/API workflows. NeoExit's supplied README describes an independent service exposing SOCKS5/HTTP; it is not itself a native Xray outbound. Its supplied license also restricts redistribution/modification, so code must not be copied into IDONT PANEL without permission. A compliant external-service integration remains to be implemented.
- Owner-only quick-management Telegram bot workflows.
- Finance backend, database schema/migrations, role-isolated accounting, dashboard and export.
- Full representative MTProto public-address administration, per-node overrides, and actual client link/QR generation based on the configured public address.
- Completion and end-to-end verification of Telegram, Discord and generic webhook notification workflows/UI.
- Remaining subscription/client presentation and lifecycle changes from the agreed scope.
- Performance profiling, query/polling optimization and load tests. No 20,000-concurrent-user claim is made.

## Validation limits

- Only the modified MTProto router was syntax-compiled in this pass.
- Full pytest, frontend typecheck/build, migration upgrade/downgrade, integration tests and load tests have not been run.
- Installer and updater scripts were not modified.

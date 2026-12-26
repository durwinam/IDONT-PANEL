# Build report — PasarGuardPro 6.6.8-dev

## Scope
This release corrects the distinction between Telegram MTProto proxy creation and VPN configuration generation. The original PasarGuard Create Configuration and Get Configuration flows are intentionally left unchanged. MTProto remains a separate supervised Node service managed through the dedicated MTProto UI/API.

## Host behavior
- The Host editor and Host endpoint generation semantics are restored to the supplied original PasarGuard source.
- Only the Owner can create global Host records.
- The Owner assigns existing Hosts to each non-owner admin in Hosts → Personal Hosts. Non-owner Host list/detail APIs are scoped to assigned Hosts; canonical Host write APIs are Owner-only.
- A migration removes previous implicit all-host grants for non-owner admins. Existing admin subscriptions may therefore have no Hosts until the Owner assigns them.
- Per-admin preferences only affect subscription visibility, display remark, and ordering; they do not mutate the underlying Host network/security settings.

## MTProto
The existing MTProto Node sidecar/API/UI is retained as a separate Telegram proxy service. It does not create Xray/VLESS/WireGuard user configurations or alter the original user configuration workflows.

## Validation
See release validation notes supplied with the ZIP. Production deployment, live firewall reachability, and real Telegram client connectivity still require verification on the target VPS.

## Checks performed in the build environment
- Python compileall passed for Panel application, entry point, and tests.
- Bash syntax and installer/updater `--help` checks passed.
- All dashboard locale JSON files parsed successfully.
- TypeScript/TSX syntax transpilation passed for the changed Host page and Host dialog.
- Alembic revision graph has a single head, the new Owner-assignment migration.
- The user-table configuration actions and subscription retrieval modal are byte-for-byte unchanged from the supplied original `panel-main 4.zip` source.
- Full pytest collection could not run because the build environment is missing `aiosqlite`.
- Full dashboard build could not run because Bun is unavailable and the installed Node.js (22.16.0) is below the project's declared requirement (>=22.18.0).
- No live VPS, public firewall, production TLS, or real Telegram client test was performed.

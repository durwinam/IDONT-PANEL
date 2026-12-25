# Build report — PasarGuardPro Panel 6.6.5-dev

## Implemented in this source iteration
- Advanced management navigation is now labeled Nodes / گره‌ها (Nodes), replacing the old PasarGuardPro Management visible label.
- Nodes workspace now links directly to Core configuration and presents Inbound quota/coefficient controls, WARP Manager, Telegram MTProto, and per-node Inbound usage history chart access.
- Inbound usage history chart is connected to the existing `useGetInboundUsage` API through the shared `InboundUsageChart` component.
- Persian, English, Russian and Chinese locale entries added for the new Nodes workspace.
- Panel version identifiers, dashboard package version, installer defaults, documentation and Docker image default aligned to 6.6.5-dev.

## Validation
- Python `compileall` for `panel/app`: passed.
- Bash syntax checks for `panel/install.sh`, `panel/install-pro-safe.sh`, and `panel/update.sh`: run during packaging.
- JSON parsing for all four locale files: run during packaging.
- ZIP integrity and SHA-256 manifest: run during packaging.
- Dashboard build/typecheck: not run; this runtime has Node 22.16.0 while dashboard requires >=22.18.0, Bun and dashboard dependencies are not installed.
- Full Go Node build: not run; prior 6.6.4 report records required Go 1.27.3 while available toolchain is Go 1.23.2. Node source is unchanged in this patch.
- Live DB migrations, live Node, real MTProto daemon, WARP route isolation, independent Subscription domain/TLS and VPS rollback: not tested.

## Not claimed complete
- Additional native Core backends (sing-box/MTProto) are not implemented by the current Node core RPC runtime. MTProto remains a separate sidecar manager.
- The second subscription port is now implemented as a route-restricted socket, but it shares the Panel process and TLS certificate; independent certificate lifecycle/service deployment is not included.
- Durable non-reset user traffic accounting and production validation remain outstanding from the 6.6.4 audit.

This is an engineering preview, not production certification. Back up the database and persistent data and validate on a staging installation before deployment.


## Follow-up hardening and navigation patch
- Renamed the Nodes landing-page heading to External Nodes / گره‌های خارجی to distinguish remote Node agents from WARP management.
- Added a dedicated WARP Management tab and page. It lists configured remote Nodes and opens each Node's existing isolated WARP profile manager.
- Renamed the advanced Node workspace to Inbound, MTProto & Usage so per-inbound quotas, coefficients, usage history and the separate MTProto service manager are discoverable.
- Added API-level validation preventing reserved `mtproto` and `singbox` database enum values from being created as Core backends while the Node runtime cannot execute them. This avoids persisting Core records that would fail during Node startup.

## Remaining engineering blockers
- Native sing-box Core is still not implemented: it requires a Node backend process adapter, lifecycle/health/version/log handling, user synchronization and stats semantics, plus Panel core validation and integration tests. The current sing-box subscription exporter is not a sing-box server Core.
- MTProto remains a supervised `mtg` sidecar service managed per Node; it is not an Xray/Node Core backend or an inbound protocol option in the Core selector. The sidecar API and UI exist separately.
- The subscription listener is now configurable in Settings → Network and isolated to subscription routes, but it shares the Panel process and TLS certificate; independent certificate lifecycle/service deployment is not included.
- Dashboard build/typecheck and Go Node tests require newer toolchains than available in this build environment (Node >=22.18.0, Go 1.27.3); live Node/MTProto/WARP/TLS integration remains unverified.

## Validation performed for this follow-up
- `python -m compileall -q panel/app panel/tests`: passed.
- `bash -n panel/install.sh panel/install-pro-safe.sh panel/update.sh`: passed.
- English, Persian, Russian and Chinese locale JSON parsing: passed.
- TypeScript parser pass over touched route/page files: no syntax diagnostics; full typecheck could not resolve dependencies because `node_modules` is absent.
- Pytest collection was blocked because `aiosqlite` is not installed and network access is unavailable.
- Go tests were blocked because Go 1.27.3 is required by `node/go.mod`, Go 1.23.2 is installed, and downloading the required toolchain was blocked by network/DNS restrictions.
- The supplied 3x-ui source is GPL-3.0. It was inspected as a behavioral/architectural reference only; no 3x-ui source code was copied into this project. Any future direct code reuse would require a separate GPL-3.0 compatibility and distribution review.


## Subscription listener and inbound accounting correction
- Replaced the previous transparent `socat` port forward with a second Uvicorn socket sharing the same application lifecycle. Requests on the secondary socket are restricted to the configured subscription path and `/health`; dashboard and management API paths return 404. The same TLS certificate is used by both listeners.
- Added Settings → Network & Subscription Port with validation, persistent configuration in `/var/lib/pasarguard/network-settings.json`, active-vs-desired state, and an explicit restart requirement. The secondary listener requires one Uvicorn worker and cannot be combined with UDS or debug auto-reload.
- Fixed Inbound quota accounting: quota counters now advance by real Upload + Download deltas only. Per-Inbound billing coefficients remain part of user traffic accounting and no longer inflate/shrink the Inbound real-byte cap.
- Added regression tests for raw-byte quota thresholds and repeat transitions.
- The subscription listener still uses the Panel's configured TLS certificate; a separate hostname must resolve to this server and be covered by that certificate. Firewall rules for a port changed from the UI must be opened at the VPS/provider firewall.


## Follow-up: second port and Inbound accounting
- Added a real second Uvicorn socket restricted to the configured subscription URL path plus `/health`; verified route-guard implementation for HTTP and WebSocket scopes by source inspection.
- Added Settings → Network & Subscription Port API/UI with atomic persistent configuration, active-vs-desired port state, port conflict validation, restart notice and automatic port injection into newly generated subscription URLs.
- Added automatic healthcheck discovery of the configured secondary port from the mounted data volume.
- Uvicorn two-socket smoke test passed: primary management route accepted; secondary management route returned 404; secondary subscription and health routes were accepted.
- Inbound quota counters now use raw aggregate Upload + Download deltas. Added focused regression cases for exact quota threshold crossing, no repeated transition, and unlimited quota. Existing accumulated counters may include the old coefficient-based calculation; the Inbound dialog now explains the one-time reset needed to establish a clean real-byte baseline.
- Validation: Python compileall passed; Bash syntax checks passed; all four locale JSON files parsed and required keys were present; TypeScript parser checks passed for all touched TSX files; URL port rewrite and raw-byte quota helper checks passed.
- Full pytest collection remains blocked by missing `aiosqlite`; dashboard build/typecheck remains unavailable because Bun/dependencies are absent and installed Node is below the project's declared minimum. Live multi-port TLS/firewall and remote Node integration still require staging verification.

# PasarGuardPro Panel 6.7.12-dev

- Added per-admin allowed-group restrictions, persisted independently of shared role definitions and enforced by existing group validation for user and template operations.
- Added successful Node heartbeat persistence, Panel-to-Node request latency, and connection-duration telemetry to live Node statistics.
- Added compact Node status/diagnostics drawer with live CPU, RAM, network rates, uptime, API round-trip, heartbeat and basic connectivity checks.
- Added the Branding settings route to the dashboard router.
- Added Personal Hosts to the Users navigation for administrators with host-read access.
- Reordered Node management tabs to Core, MTProto, WARP.
- Removed the duplicate WARP Manager shortcut from the Pro management page; the dedicated WARP tab remains the single management entry.
- Hardened update build-context normalization for quoted and absolute APP_DIR/source paths.

# Build report — PasarGuardPro Panel 6.6.9-dev

## Base and scope
- Base: supplied PasarGuardPro Panel 6.6.8-dev source archive.
- Separate Node source: PasarGuardPro Node 0.6.5-dev.
- The Panel and Node remain separate sources/services.

## Implemented
- Added the My Hosts entry under the Hosts sidebar group and a dedicated route that opens the existing personal-host preferences dialog.
- Made the existing personal-host dialog controllable by the new route while preserving its normal in-page trigger.
- Added account expiry date / remaining days / unlimited state to both compact and expanded admin profile menus.
- Moved Network & Subscription out of the Settings page tab strip and into the Owner-only Settings sidebar submenu.
- Added Owner-only UI route gating and Owner-only API dependency for network listener settings.
- Kept the two-listener model: primary Panel port plus independent subscription-only port. Existing port validation, listener isolation, restart-required handling, and URL generation remain in place.
- Added WARP Management to the Nodes submenu for admins with `nodes.update_core`; existing per-Node WARP profile enable/disable and synchronization rollback logic is retained.
- Preserved the supplied 6.6.8-dev Host ownership/assignment behavior and original PasarGuard configuration creation/retrieval flows.

## Validation performed
- Python `compileall` for the Panel application passed.
- JSON parsing for every dashboard locale file passed.
- TypeScript/TSX syntax transpilation passed for all changed dashboard files (sidebar, profile menu, Hosts page/dialog, Settings page, Network page, and router).
- `bash -n` passed for the Panel install scripts and Node install/update scripts; safe installer help commands were also invoked.
- Focused pytest collection was attempted for network listener, WARP profiles, personal-host preferences, and admin expiry tests, but collection is blocked because `aiosqlite` is not installed in the build environment. Installing it was not possible because package network access is unavailable.
- A full dashboard typecheck/build could not be completed: dashboard dependencies are not installed, Bun is unavailable, and the available Node.js runtime is 22.16.0 while the project declares >=22.18.0.

## Not performed / not claimed
- No live VPS installation or update.
- No production database migration.
- No public firewall, DNS, TLS, or external subscription-port reachability test.
- No live Panel-to-Node registration or real WARP egress verification.
- No real Telegram client MTProto connectivity test.
- No full Go build/test: available Go is 1.23.2, below the toolchain declared by this Node source.

## Release status
- Source package only; deployment: false.
- Run the release on a staging VPS with a verified backup before production use.

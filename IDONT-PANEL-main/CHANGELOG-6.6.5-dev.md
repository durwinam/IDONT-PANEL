# PasarGuardPro Panel 6.6.5-dev

## Changes
- Replaced the legacy PasarGuardPro-specific management title with the unified **Nodes** / **گره‌ها (Nodes)** navigation label.
- Reworked the advanced Nodes page to expose core configuration navigation, per-node Inbound policy controls, WARP Manager, Telegram MTProto management, and per-node Inbound traffic history charts in one consistent workspace.
- Added localized Nodes advanced-management labels for Persian, English, Russian, and Chinese.
- Synchronized Panel runtime, installer, dashboard package, README and Docker image version defaults to 6.6.5-dev. This fixes the prior 6.6.4 archive's visible/runtime version drift.

## Important implementation boundary
This patch does not add unsupported Core backends. The Node RPC runtime in this source still implements Xray and WireGuard as core backends; MTProto remains a managed Node sidecar service, not a Core backend. The optional subscription port is a second, route-restricted socket in the same Panel process and uses the same TLS certificate; it is not a separately deployed service with an independent certificate-renewal lifecycle.

## Subscription listener and Inbound policy fix
- Added Settings → Network & Subscription Port. The selected port is persisted under the Panel data volume and applied after a service restart. Newly generated subscription URLs automatically use the active subscription port.
- Replaced the old transparent TCP forward with a second Uvicorn socket. The secondary port permits only the configured subscription path and `/health`; management APIs, dashboard routes and WebSocket management access are rejected.
- Added startup validation for port conflicts, UDS mode, debug reload and multi-worker mode. The listener currently requires one Uvicorn worker. Both sockets use the configured Panel TLS certificate.
- Corrected Inbound quota accounting to count actual Upload + Download deltas only. Per-Inbound coefficients continue to affect user billing statistics, not the real-byte Inbound cap.
- Made the per-Inbound coefficient input explicitly depend on the override switch and clarified the real-byte quota semantics in the UI.

# IDONT PANEL 0.8.0 — staged feature rollout

This archive is based on the supplied `IDONT-PANEL-0_6_8-fixed4-menu-patched.zip` source.

## Included in this build

- Version metadata updated to `0.8.0`.
- Added bounded, on-demand host probes: ICMP (5 packets with packet-loss percentage), TCP connect latency, and TLS handshake latency. Each probe is independently capped at 10 seconds and host concurrency is limited to 12.
- Added lightweight detailed system health API (database `SELECT 1`, process CPU/memory snapshot, API liveness).
- Added allocated traffic aggregate APIs for the signed-in admin and owner-wide per-admin breakdown.
- Added owner-only CSV export, optionally filtered by admin ID.

## Important scope notes

This is a **staged backend build**, not a claim that every requested 0.8.0 feature is complete. The following still require integration and verification before production use:

- Dashboard UI/localization for the new APIs and the minimal allocated-traffic card.
- Persistent probe history, scheduled probe jobs, Check-Host/Iran vantage-point integration, and node-origin probing.
- Audit log persistence and the five-most-recent-per-admin UI.
- Live WARP status integration in Warp Settings.
- Full service/job heartbeat diagnostics.
- Internal Backup UI and downloadable archive using the unchanged ITP-Backup 1.2.4 backup logic.
- Internal Restore upload using the unchanged ITP-Migrator 1.5.20 restore logic, including safety backup and recovery orchestration.

The original ITP-Backup and ITP-Migrator source archives were not modified. Their restore/backup code has not been embedded in this staged build yet; this is intentionally disclosed rather than shipping an unsafe half-wired restore path.

## API endpoints added

- `GET /api/host/health` — on-demand ICMP/TCP/TLS probe for visible enabled hosts; requires `hosts.read`.
- `GET /api/system/health/detailed` — lightweight dependency/process snapshot; requires `system.read`.
- `GET /api/system/allocated-traffic` — requesting admin's aggregate, owner sees all users.
- `GET /api/system/allocated-traffic/admins` — owner-only per-admin aggregate.
- `GET /api/users/export.csv` — owner-only CSV; optional `admin_id` filter.

## Validation

- Python syntax compilation passed for the added router and router registration.
- Full backend test suite, frontend build, migration test, and real VPS integration tests were not run in this environment. Test on a staging VPS before production deployment.

## Installer: automatic port freeing
- Busy install ports (panel, DB, SSL HTTP, secondary) are now freed automatically: Docker container / systemd service (+socket) / process is stopped (no data deleted), force-kill as last resort.
- Protected owners (sshd, dockerd, PID 1) on the panel port: next free port is chosen automatically.
- Works without ss/lsof (python3 fallback). `IDONT_AUTO_FREE_PORTS=false` restores the interactive prompt.

## UI / Restore
- Sidebar decluttered: Backup & Restore and Audit Log moved under Settings (menu + settings tab bar); Host Health moved under Hosts; Users right below Dashboard.
- Fixed the sidebar "Statistics" label (translation key resolved to an object, showing a long error text).
- Restore added: upload an ITP-Backup / ITP-Migrator ZIP, safety backup first, DB + files restored, panel restarted (POST /api/backup/restore, GET /api/backup/restore/status).

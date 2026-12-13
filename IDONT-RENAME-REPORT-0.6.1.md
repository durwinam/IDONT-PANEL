# IDONT PANEL 0.6.1 — project namespace migration

## Canonical names applied
- Default application directory: `/opt/idontpanel`.
- Default persistent data directory: `/var/lib/idontpanel`.
- Installer helper cache: `/usr/local/lib/idontpanel-scripts`.
- Installer state directory: `/var/lib/idontpanel-install`.
- Backup root: `/var/backups/idontpanel`.
- Main management command: `/usr/local/bin/idontpanel`; short alias: `/usr/local/bin/idont`.
- Certificate reload helper: `/usr/local/sbin/idontpanel-cert-reload`.
- Compose project namespace: `idontpanel` for new deployments and updater selection when no legacy deployment is active.
- Panel container: `idontpanel`.
- Database containers: `idontpanel-postgresql`, `idontpanel-timescaledb`, `idontpanel-mysql`, or `idontpanel-mariadb` according to the selected engine.
- PgBouncer and pgAdmin containers: `idontpanel-pgbouncer` and `idontpanel-pgadmin`.
- Fork-owned environment variables use the `IDONTPANEL_` prefix.

## Compatibility retained intentionally
- The Compose service key remains `pasarguard` because installer/updater health checks and the upstream in-container CLI depend on that service identifier. Its actual container name is `idontpanel`.
- The in-container data path `/var/lib/pasarguard` remains unchanged; only the host bind-mount path changes to `/var/lib/idontpanel` for new deployments.
- The upstream encryption key name and encrypted JSON marker `__pasarguardpro_encrypted_v1__` are preserved to avoid making existing encrypted records unreadable.
- The upstream version marker filename `PASARGUARDPRO_VERSION` is preserved because installer and release tooling require that exact file name; its contents/version were not changed.
- Legacy default install/data directories are detected when present so existing installations are not silently abandoned. The fast updater recognizes the legacy Compose project label when managing an existing deployment.
- Existing `.env` values using fork-owned `PASARGUARDPRO_*` keys are migrated to `IDONTPANEL_*` keys, without overwriting already-present new keys.

## Validation
- `bash -n install.sh`, `bash -n install-pro-safe.sh`, and `bash -n update.sh`: passed.
- Python compile check for `main.py`, `cli`, and `app`: passed.
- `tests/test_cert_reload_hook.sh`: passed.
- `tests/test_acme_issue_guard.sh`: passed.
- `tests/test_official_installer_adapter.sh`: passed.
- Targeted pytest collection was attempted but could not run because the environment lacks the `aiosqlite` dependency. No claim is made that those pytest tests passed.
- Docker image build and frontend/Bun build were not run in this environment.

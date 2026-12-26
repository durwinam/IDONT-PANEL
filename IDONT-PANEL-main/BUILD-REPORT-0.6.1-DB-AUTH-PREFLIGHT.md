# IDONT-PANEL 0.6.1 — Database authentication preflight

## Change

The installer now verifies a real SQL authentication round-trip through the generated PgBouncer service using the exact `DB_USER`, `DB_PASSWORD`, and `DB_NAME` configured for the Panel. A running PgBouncer process is no longer treated as proof that authentication works.

If the preflight fails, the installer stops the Panel container and reports the database/PgBouncer credential issue. It does not remove database volumes or reset database users.

## Compatibility

- Panel version remains 0.6.1.
- PostgreSQL/TimescaleDB remains configured for SCRAM-SHA-256.
- SQLite, MySQL, and MariaDB installation paths are unchanged.
- No Panel application tables, user records, password hashes, or migration logic were modified.

## Validation

- `bash -n install.sh`: passed.
- `bash -n install-pro-safe.sh`: passed.
- Live Docker deployment/authentication was not run in this build environment.

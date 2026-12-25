## 0.8.9 — Backup restore / migration alignment with ITP-Migrator 1.5.20

Panel-side restore (`app/embedded/itp_backup/restore_migrator.py`) now matches the migrator fixes 1.5.17–1.5.20:

- Restoring no longer overwrites the installed `docker-compose.yml`.
- The archive `.env` is merged: destination `DB_*`, `POSTGRES_*`, `MYSQL_*`, `SQLALCHEMY_DATABASE_URL`, `UVICORN_HOST`, `UVICORN_PORT` are kept; destination-only keys are preserved. Fixes "SASL authentication failed" after restore.
- PostgreSQL dumps are sanitized before loading: `\connect`, `CREATE/DROP/ALTER DATABASE` and role statements for the destination user / `postgres` are removed, so credentials and target database stay intact.
- Missing `globals.sql` no longer crashes the restore.
- Layout aliases accepted: `var/lib/pasarguard/` (data) and `pg_dump/` (database), besides `pasarguard_data/` and `db_dump/`.
- `UVICORN_SSL_*` paths that do not exist after restore are repointed to `<data>/certs/<file>` when present.
- `update.sh`: brace the `${_rev}` expansion (shellcheck SC1087).

- Restore keeps destination `IDONTPANEL_*` / `IDONT_*` installer keys from the installed panel (matches ITP-Migrator 1.5.21).

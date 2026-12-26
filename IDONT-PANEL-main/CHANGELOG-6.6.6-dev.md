# PasarGuardPro Panel 6.6.6-dev

## Installer and update reliability
- Added a dedicated root-level `update.sh` command with a process lock, source-bundle validation, Docker Compose preflight, persistent-data backup-space check and clear current/target version reporting.
- Kept the ZIP-driven Panel update flow: source staging, database-storage verification, `.env` and Compose snapshots, persistent-data archive, image rebuild, Panel-only recreation, health check and rollback attempt.
- Updated Panel version metadata consistently to 6.6.6-dev across runtime, package metadata, dashboard package, installer and Compose defaults.
- Clarified that Panel updates do not restart or update remote Node services.

## Scope
- This is an installer/update reliability and version-alignment release. Existing Panel features and the separate Node architecture are retained.

# 0.8.5
- update.sh: database container is no longer force-recreated; it is only ensured running (--no-recreate).
- "no such service" for the DB service is no longer fatal (no rollback); DB step is skipped.
- Panel update is only rolled back if the database is genuinely not ready.
- Version bumped to 0.8.5.

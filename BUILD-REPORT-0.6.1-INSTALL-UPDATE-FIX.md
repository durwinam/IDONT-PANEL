# IDONT PANEL 0.6.1 — Install/Update Fix

## Confirmed build failure cause
The ZIP omitted `app/models/__init__.py` while application modules import `app.models.stats` and `app.models.admin`. This allowed an ambiguous module resolution and caused the Docker Python-builder import check to fail with `app.models is not a package`.

## Changes
- Added a non-eager `app/models/__init__.py` package marker.
- Added Docker build validation requiring the package marker.
- Added source-integrity checks in the clean installer and fast updater for the models package and required migration files. An incomplete ZIP now fails before destructive clean-install actions or update staging.
- Fixed the persistent clean-install worker to carry forward the already-entered `CLEAN` confirmation, avoiding a second destructive-consent prompt when the worker re-executes the wrapper. The SSL/installation wizard and final installation-plan confirmation remain interactive.
- Preserved Panel version 0.6.1, application features, migrations, TimescaleDB/PgBouncer setup, and the data-preserving update/rollback flow.

## Checks performed
- Python `compileall` for `app/`: passed.
- Bash syntax checks for `install.sh`, `update.sh`, and `install-pro-safe.sh`: passed.
- Python import-path resolution check: `app.models` resolves as a package and `app.models.stats` resolves to the intended module.
- ZIP integrity and required version/source/migration checks: passed.

## Not run
A complete Docker image build and live application startup were not possible in this environment: Docker is unavailable, and the required Python 3.14 standalone runtime could not be downloaded because network access was unavailable. The package/build fix is statically validated, not claimed as a successful live VPS build.

## Deployment safety
Use the normal data-preserving `update` path after taking a verified backup. Do not use `--clean-install` to apply this repair. The clean-install option remains destructive by design.

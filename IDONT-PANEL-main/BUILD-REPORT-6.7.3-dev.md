# Build Report — PasarGuardPro Panel 6.7.3-dev

## Implemented
- Per-user `speed_limit_mbps` schema, persistence, API serialization, create/edit form, and edit prefill.
- Added forward migration `b8d3e6f1a902` after the current single Alembic head `a7c9e2f4b6d8`.
- Default `0` preserves existing behavior and means unlimited.
- No changes to subscription generation, Host access logic, config generation, or Node user synchronization.

## Important limitation
- This is a configuration/persistence preview only. The current Xray/Node traffic pipeline has no per-user rate shaper. A positive value is stored and returned but is not yet enforced against actual download/upload throughput. Do not sell or assign a positive value as an effective traffic cap.

## Validation
- Python compileall: see release validation.
- Migration graph: checked for one head after adding the migration.
- Frontend build and live DB migration require the deployment environment and are not claimed as completed here.
- No VPS deployment or real traffic shaping test was performed.

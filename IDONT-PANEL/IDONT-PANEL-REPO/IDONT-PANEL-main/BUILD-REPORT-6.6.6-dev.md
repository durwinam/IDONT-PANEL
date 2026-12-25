# Build report — PasarGuardPro Panel 6.6.6-dev

## Changes
- Panel version advanced one patch step from 6.6.5-dev to 6.6.6-dev.
- Added root-level `update.sh` as the documented update entry point.
- `update.sh` serializes updates with `flock`, validates the source bundle, existing Compose deployment, `.env`, persistent-data directory, Docker Compose config and available backup space.
- The existing ZIP updater remains responsible for database mount verification, snapshots, persistent-data archive, image build, Panel-only recreation, health polling and rollback attempt.
- Node updater added separately in the Node package; Panel updater does not operate remote Node services.

## Validation performed
- Bash syntax checks for both installers and update scripts.
- Installer help output checks.
- Version metadata consistency checks.
- ZIP integrity and SHA-256 checks after packaging.

## Not claimed complete
- No live VPS installation or update was performed.
- No live database migration/rollback was exercised.
- Full frontend build and complete Python test suite require dependencies/toolchains not guaranteed in this packaging environment.

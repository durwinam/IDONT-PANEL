# Build and validation report — 6.7.12-dev

## Completed static checks
- Python compileall passed for app and CLI sources.
- Bash syntax checks passed for Panel install/update scripts.
- Migration files parse successfully and the migration graph has one new head: `1a9c7e4d2b60`.
- Frontend TypeScript build could not be completed because dashboard dependencies are not installed in the build environment.
- Panel pytest could not be collected because `aiosqlite` is not installed in the build environment.
- Docker image build was not run.

## Runtime validation still required
- Apply migrations against a disposable copy of the supported database before production rollout.
- Build the Panel image and dashboard with the pinned project toolchain.
- Verify admin group scoping through the API using two admins sharing the same role but assigned different group sets.
- Verify Node heartbeat and diagnostics against both gRPC and REST Node connection modes.
- Verify existing Node traffic reconciliation against live Xray and WireGuard counters.

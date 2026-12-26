# PasarGuardPro 6.7.14-dev

## Installer performance

- Panel installer checks whether required Debian host packages are already installed and skips an unnecessary `apt-get update` when they are.
- Node installer performs the same package-state check and installs only missing prerequisites, avoiding a second redundant APT metadata refresh on systems that already have the required packages.
- Docker Compose installation still refreshes APT metadata when the Compose plugin is genuinely missing.
- Docker image BuildKit package/layer caches and Node Go module caches remain enabled; no health, backup, migration, or security validation was removed.

## Compatibility

- Panel remains version 6.7.14-dev; independent Node remains 0.6.10-dev.
- This release does not change SSL challenge behavior or the current port-80 requirement for HTTP-01. DNS-01 support is a separate pending change.
- Panel and Node share a four-hour APT metadata freshness marker, avoiding repeated repository refreshes during a fresh complete installation.

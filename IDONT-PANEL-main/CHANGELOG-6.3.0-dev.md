# PasarGuardPro 6.3.0-dev

## Critical fixes
- Fixed AdminDetails datetime annotations using the timezone-aware OptionalAwareDatetime type; added a Docker image build-time application-factory preflight that imports the complete route and job graph before the image can be published.
- Removed Node API keys and authenticated proxy URLs from standard Node responses; only `nodes.update` administrators can retrieve editable Node secrets, while public responses expose presence indicators.
- Added Fernet encryption at rest for Node API keys, authenticated proxy URLs, and per-node WARP profile payloads, with a data migration and a persistent installer-managed encryption key.
- Tightened Node API port and UUID validation; rejected the all-zero API key.
- Made invalid Node listener addresses fail fast instead of silently binding to loopback.
- Removed API key value from Node installer output; added protected retrieval instructions.
- Added UFW allow-listing for a trusted Panel IP/CIDR, explicit opt-in for public ports, strict existing TLS certificate/key/expiry/SAN checks, and a pinned Xray release default.
- Strengthened WARP WireGuard key, endpoint, and allowed-IP validation.
- Prevented overlapping enabled WARP profiles from claiming the same inbound on one Node.

## Deployment
- Added prebuilt-image pull/local-image reuse before local Docker build; local builds no longer force-pull every base image.
- Added early detection of repeated Panel container restarts and clearer diagnostics.
- Aligned Panel package, lockfile, Dashboard, and release version metadata.

## Validation caveat
This source release requires full CI and deployment validation. No live VPS deployment or registry publication is claimed by this package.

## Installer parity revision
- Replaced the clean-install entry point with a checked adapter around the pinned official `PasarGuard/scripts` installer snapshot (`95845c7638dd02f59cbc88443424cf56f428c071`). Its prompts, step order, dependency checks, SSL wizard, Compose deployment flow, optional Node prompt, and management command flow remain upstream-driven.
- Added the Pro-specific adaptations only where required: `pasarguardpro` command/project identity, `/opt/pasarguardpro` and `/var/lib/pasarguardpro` host paths, local Pro Docker build, Pro encryption key generation, and container-compatible in-container paths.
- Isolated the Pro shared-installer cache at `/usr/local/lib/pasarguardpro-scripts`; the original `/usr/local/bin/pasarguard` and original PasarGuard data directories are not reused or overwritten.
- Namespaced database bind mounts and pgAdmin container/volume detection to avoid treating an original PasarGuard database volume as Pro data.
- Preserved the data-protecting legacy installer as `install-pro-safe.sh` for existing Pro deployments and recognized legacy layouts.
- Added ACME no-change/renewal-window handling so an existing certificate can be reused without forcing reissuance; a genuine ACME error remains fatal and does not trigger deletion of the previous certificate directory.

## Installer validation
- Passed Bash syntax checks for both installer paths and Python syntax validation for the upstream adapter patcher.
- Passed a fixture-based adapter test covering the pinned upstream function/anchor replacements, Pro paths, source build, encryption key insertion, namespaced volume checks, branding, and ACME guard integration.
- The real upstream download, full Docker Compose build, and live VPS installation were not executed in this build environment; the adapter itself verifies each required upstream anchor and aborts before installation if the pinned source does not match.
- Added the Pro `healthcheck.sh` as the Compose healthcheck, retained the official Compose lifecycle and optional Node prompt, and added bootstrap checks for curl, Python 3 and OpenSSL.
- Added safe source-tree replacement for ZIP-driven updates, retained the previous source tree as a rollback backup, and blocked updates when no Pro Compose deployment exists.
- Canonicalized and guarded APP_DIR/DATA_DIR so Pro cannot be pointed at the original PasarGuard default paths.

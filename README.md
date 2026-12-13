# IDONT-PANEL

IDONT-PANEL can be installed directly from the complete source ZIP. **A GitHub
Release, GitHub source publication, or populated `main` branch is not required
for ZIP-based installation.** The extracted ZIP is the source of truth for that
installation, and Clean Install always builds from that exact local source.

## Clean install from the extracted ZIP (recommended)

Extract the complete IDONT-PANEL ZIP on the VPS, enter the extracted project
folder, then run:

```bash
sudo bash install.sh --clean-install --database timescaledb
```

Clean Install skips GitHub checks automatically. It validates the required
local source files before asking for destructive confirmation, then runs the
installation wizard and builds the Panel from the extracted ZIP. It does not
need a GitHub Release or a complete GitHub repository. To force local ZIP
source for a non-clean install as well, add `--local-source`.

Example:

```bash
sudo bash install.sh --local-source --database timescaledb
```

The `--clean-install` option permanently removes the existing Panel `.env`,
database, users, settings, certificates stored in Panel data, and persistent
Panel files after the installation plan is confirmed. Keep a verified backup
before using it. The separately installed IDONT NODE services are not part of
this Panel clean reset.

## Optional GitHub synchronization

For ordinary non-clean install/update operations, the installer may check the
repository's `main` branch and use it only if it contains a complete validated
Panel source tree. If it is empty/incomplete or unreachable, the extracted ZIP
remains usable. Set `IDONTPANEL_LOCAL_SOURCE=1` or pass `--local-source` to skip
that optional check. `IDONTPANEL_REQUIRE_GITHUB=1` is an explicit opt-in that
requires a complete GitHub source snapshot; do not use it for ZIP-only installs.

## Important repository publication note

The repository must contain the complete Panel source tree at its root (so
`install.sh`, `update.sh`, `PASARGUARDPRO_VERSION`, `Dockerfile`, `uv.lock`,
`app/` and `dashboard/` are present). A README-only repository cannot provide
Panel binaries or source updates. Publish this ZIP's `IDONT-PANEL/` contents to
`main` before expecting GitHub-only installs/updates to work.

Before updating an existing production installation, keep a verified backup
of the database, `.env`, encryption key and persistent data directory.

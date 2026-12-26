# IDONT PANEL 0.6.1

## Admin My Hosts control
- Added a per-admin `my_hosts_enabled` setting with a database migration.
- Added the setting to both admin creation and editing, directly above Allowed Groups.
- Hides My Hosts navigation and the personal-host dialog for admins whose setting is disabled.
- Enforces the setting on both personal-host preference API endpoints.

## Localization
- Added Persian, English, Chinese, and Russian labels and descriptions for My Hosts and Allowed Groups.
- Added Persian, English, Chinese, and Russian Speed Limit labels and help text.

## VIP TEMPLATE
- Made VIP TEMPLATE the default style for users without an existing saved style preference.
- Set the default VIP palette to Graphite Coral and updated the VIP base palette to graphite surfaces with coral accents.
- Existing saved user theme selections remain intact.

## Compatibility and validation
- Existing admin accounts are migrated with My Hosts enabled to preserve their current behavior.
- Backend source files pass Python syntax compilation.
- Locale JSON files validate successfully.
- Full frontend build and runtime migration tests could not be completed in this environment because the archive does not include installed frontend dependencies or an npm lockfile, and the Python test environment is missing `aiosqlite` and `commentjson`.

## Multi-client MTProto management (source integration)

- Added a dedicated multi-client MTProto Inbound manager in the Node dialog while preserving the legacy single-secret proxy manager.
- Added per-client secret links and QR codes, independent enable/disable, quota, expiry, quota reset, live traffic statistics, and inbound diagnostics controls.
- Added authenticated Panel-to-Node API routes for inbound and client lifecycle operations. Panel release version remains `0.6.1`.

## MTProto runtime dependency fix

- Moved `httpx>=0.28.1` from the development-only dependency group into the Panel runtime dependencies.
- Updated `uv.lock` so `httpx` is part of the production dependency graph and remains pinned to the already-resolved `0.28.1` release.
- Added a Docker build-time assertion that imports `httpx` and the Panel MTProto client in the production virtual environment, preventing an image from being published without the required runtime dependency.

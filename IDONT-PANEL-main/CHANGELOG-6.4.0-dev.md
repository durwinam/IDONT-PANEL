# PasarGuardPro 6.5.0-dev

## Panel and dashboard
- Completed PasarGuardPro branding in the dashboard shell, PWA metadata, CLI and installer-facing labels; removed unrelated upstream promotional surfaces and upstream release-check UI from the dashboard shell.
- Added a dedicated PasarGuardPro Node management tab so per-inbound policy, WARP profile and Telegram MTProto controls are directly discoverable instead of being available only in the per-Node overflow menu.
- Added inbound usage/quota visualization, including used bytes, configured maximum and quota progress.
- Added owner-managed per-admin host assignment and visibility, plus self-service display overrides. Existing admins keep all previously configured hosts enabled by default.
- Added an optional second TCP entry point (`PASARGUARDPRO_SUBSCRIPTION_PORT`) that forwards to the primary Panel listener without running a second application or database worker. TLS is passed through unchanged.
- Added a ZIP-driven Panel update flow with a pre-update snapshot of `.env`, Compose configuration and the full local persistent data directory; it builds the Panel from the extracted ZIP, updates only the Panel service, waits for health, and attempts rollback from the snapshot on failure.

## Database
- Additive migration `b7e4c1a9d2f6` adds `admin_host_preferences.is_enabled`. Existing rows default to enabled; no existing host assignment or subscription behavior is removed.

## Validation status
- Source-level checks are recorded in the accompanying build report. Docker image build, Bun dashboard build and live VPS update are not claimed unless completed in the build environment.

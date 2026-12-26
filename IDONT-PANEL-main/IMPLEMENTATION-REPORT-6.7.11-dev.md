# PasarGuardPro 6.7.12-dev — My Hosts & Per-admin Branding

## Source baseline
- Panel: continuation of the previously generated PasarGuardPro Panel 6.7.10-dev source.
- Node: unchanged from the supplied/generated PasarGuardPro Node 0.6.10-dev package; this task changes panel UI/API only.
- Upstream reference: PasarGuard/panel PR #1185 (My Hosts). Its design and behavior were used as a reference, but the older JSON-in-Admin implementation was not copied. This fork retains its normalized `admin_host_preferences` table and Owner assignment model.

## Implemented
- Added a dedicated `/host-preferences` page with responsive cards, host name overrides, original-name reset, enabled toggle, drag-and-drop ordering, search, reset and explicit save.
- Added direct dashboard routes for `/host-preferences` and `/branding`; legacy `/settings/branding` redirects to `/branding` so the page does not depend on the nested Settings outlet.
- Added a My Hosts menu entry for every authenticated non-owner admin, independent of the general Hosts resource-page permission. Backend endpoints authorize the authenticated non-owner account and always scope reads/writes to that account's own `admin_host_preferences` rows.
- Preserved Owner-only assignment endpoints and existing subscription-time enforcement via `apply_admin_host_visibility`; per-admin preferences do not mutate shared Host records.
- Host preference saves clear the subscription configuration cache.
- Branding remains per-admin: brand name is stored in that admin's custom variables; subscription display title is stored in that admin's `profile_title`. Subscription rendering already reads those fields from the user-owning admin. Branding API now explicitly rejects Owner accounts and clears the subscription cache after save.
- Added Persian and English labels for the My Hosts page.
- Bumped panel version to 6.7.12-dev.

## Validation
- Python `compileall`: passed.
- Bash syntax checks for install/update scripts: passed.
- Persian/English locale JSON parsing: passed.
- ZIP integrity: to be verified on release archive.
- Python pytest: blocked before collection because `aiosqlite` is not installed in the build environment.
- Dashboard TypeScript build/typecheck: blocked because required packages (including React, React Router and TanStack Query) are not installed/resolvable in the environment. No claim of successful frontend build is made.
- Docker image build and live Panel/Node integration were not run.

## Notes
- PR #1185 was used as the UI/behavior reference. This fork's current SQL preference model and Owner assignment boundary were retained instead of replacing them with the upstream PR's older `Admin.host_preferences` JSON approach.
- The user requested the server-side final installation test themselves; use a staging database/server first.

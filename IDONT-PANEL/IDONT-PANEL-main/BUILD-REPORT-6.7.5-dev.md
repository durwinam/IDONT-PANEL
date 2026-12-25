# PasarGuardPro Panel 6.7.5-dev — Subscription Root-Cause Fix

## Root cause found

The blank subscription symptom for non-owner admins was caused by the Host visibility path, not by a missing subscription token:

1. `a7c9e2f4b6d8_owner_must_assign_hosts.py` blanket-updated every non-owner row in `admin_host_preferences` to `is_assigned = FALSE`.
2. `process_inbounds_and_tags()` calls `apply_admin_host_visibility()` before rendering links/configs.
3. For non-owner admins, the old visibility function discarded every Host with `is_assigned = FALSE` and every Host without a preference row.
4. `process_host()` then requires an exact match between `host.inbound_tag` and the user's assigned inbound tags. If all Hosts have already been filtered, the renderer returns an empty string, which was previously sent as a successful subscription response.

This explains why the subscription URL could open while the client received no usable configs.

## Changes

### Host visibility and subscription output
- Changed missing personal Host preference rows to inherit normal active Host visibility for non-owner admins.
- Preserved explicit Owner unassignment (`is_assigned = false`) and per-admin hidden state (`is_enabled = false`) as hard exclusions.
- Updated personal Host preferences so admins can personalize visible Hosts without gaining access to an explicitly Owner-unassigned Host.
- Changed empty subscription generation from HTTP 200 with an empty body to HTTP 409 with an actionable diagnostic message. The server log includes user ID, username, format, inbound tags, and admin ID.
- Added a forward Alembic migration to restore legacy grants cleared by the blanket update, preserving rows explicitly hidden with `is_enabled = false`.
- Changed the original blanket-clear migration to a no-op for fresh installations; the forward migration remains as a repair for databases that already applied it.

### Representative/admin subscription branding
- Added a self-service branding card to Settings → General for non-owner accounts.
- Reuses the existing account-scoped `/api/admin/me/subscription-branding` endpoints; no new global branding storage was introduced.
- Brand name appears on the hosted subscription page; subscription display name continues through the standard `profile-title` response header.
- The API changes only the authenticated admin's own custom variables and profile title.

### Second subscription port
- Retained the existing separate Uvicorn TCP socket and subscription-only route guard.
- Retained the existing URL generation and active-port behavior; no 3x-ui Go server code was transplanted.
- Important operational constraints remain: one Uvicorn worker, no UDS, debug/reload disabled, same Panel TLS certificate on both listeners, restart required after port changes, and external firewall/DNS must permit the port.

## Reference comparison
- `panel-main 4`: verified the canonical `/sub/{token}` route, user-agent based format negotiation, `/raw`, `/info`, `/apps`, `/usage`, and per-client format routes. PasarGuardPro continues to use this route contract.
- `3x-ui-main`: reviewed its separate subscription listener documentation and subscription engine. Its `subId`-based inbound/client selection is architecturally different from PasarGuard's user/inbound-tag/Host model; only the separate-listener and output-validation concepts were applied.
- `zomorod-template-main`: reviewed its per-admin branding pattern. PasarGuardPro reuses its own authenticated-admin API and existing template variables.

## Migration graph
- Static migration graph scan: 181 revisions, one head (`d9e4f7a2c105`), no missing parents. The normal Alembic command could not load the migration environment because `aiosqlite` is absent; the migration graph was checked independently from revision metadata.

## Validation
- Python `compileall` for Panel app and tests: passed.
- Bash syntax (`install.sh`, `install-pro-safe.sh`, `start.sh`): passed.
- Focused pytest collection: blocked before tests ran because `aiosqlite` is not installed in the build environment.
- Dashboard build/typecheck: not run; dashboard dependencies are not installed in this source workspace.
- Alembic migration execution against a real database: not run.
- Live Xray config import, external DNS/TLS/firewall, second-port reachability, and VPS restart: not run; these require the user's environment.

This is a test build, not a claim of production validation. The user should test on a backup/staging instance first.

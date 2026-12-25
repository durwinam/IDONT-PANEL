# PasarGuardPro Panel 6.7.8-dev — Build and Debug Report

## Source review
- The supplied PasarGuardPro source already had the Host multiplier model, API schema, CRUD persistence, Owner-protected host routes, database migration and form payload mapping.
- The missing UI symptom is consistent with the older installed source/dashboard (the reported running version was 6.7.5), not with a missing database field in the supplied 6.7.7 source.
- The multiplier field is kept immediately after the Xray subscription-template selector and uses the shared Owner RBAC helper.
- An API regression test now covers create, update and read-back of a non-default multiplier.
- The multiplier remains a persisted Host setting. It is not applied to usage billing because Xray traffic statistics cannot reliably attribute shared inbound traffic to an individual public Host alias.

## Update/install hardening
- Version markers are aligned to 6.7.8-dev across app, Python package metadata, dashboard package metadata, lockfile, installer and Compose image.
- Docker build checks that the compiled dashboard contains the multiplier UI and Persian translation.
- Successful source updates force-recreate the Panel container.
- The updater verifies the installed source marker, live Python package version and dashboard bundle before reporting success.
- Startup logs and fails fast on database migration errors.

## Subscription/ping investigation
- The supplied upstream and Pro `app/subscription/xray.py` files are identical; no Xray outbound-builder regression was found there.
- Pro-specific subscription URL construction, Host visibility preferences and cache invalidation were preserved rather than replaced with upstream code.
- The reported client-side ping timeout cannot be conclusively attributed to a source defect from the supplied source alone: no client-side ping result, target client app version or live subscription response was included.
- A full Docker/frontend build and live subscription-client ping test were not available in this environment. Do not treat those as passed.

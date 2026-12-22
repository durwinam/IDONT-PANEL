# IDONT PANEL 0.6.6 — Feature Suite

## Subscription pages
- Added an admin-scoped subscription template catalog with eight bundled choices, including the original PasarGuard page, PGClock variants, IDONT, Zomorod, PasarGuard Subscription v2, and the PasarGuard-specific NexusNet template.
- Added real preview assets and a per-admin template selection API/page. Selection is read when a user's browser subscription is rendered, so changing one admin's template does not alter another admin's users.

## External resources and Telegram proxy assignments
- Added user-scoped external share-link and HTTPS subscription URL records with create/list/update/delete APIs.
- External subscription fetches are bounded by time and response size, reject redirects, resolve only globally routable addresses, and are limited to supported configuration schemes.
- Merged enabled external resources and selected MTProto proxies into browser subscription pages, raw subscription payloads, and manual links/links-base64 subscription responses.
- Added per-user Telegram MTProto proxy selection to the user form; selection is validated against the current admin's owned proxy records.

## Sub-operators and operator MTProto
- Added owner-controlled sub-operator and operator-MTProto feature flags (default disabled).
- Added sub-operator create/list/update/delete APIs and UI with immutable creator ownership, Operator-only role assignment, group inheritance boundaries, parent quota/expiry limits, and parent-block propagation.
- Added operator-owned MTProto proxy records and APIs. Operators do not receive Node/Core endpoints; Node selection is performed server-side from connected Nodes.
- MTProto proxy creation now enables the listener only after a valid client secret is returned. Limit updates preserve omitted values; deletion invalidates cached subscription output.

## TLS and resource use
- Added/retained the panel certificate path validation endpoint and inbound UI toggle using the effective `UVICORN_SSL_CERTFILE` / `UVICORN_SSL_KEYFILE` paths.
- Added 500 MiB application file-log rotation defaults with zero retained backups when file logging is enabled, plus Docker `json-file` log rotation at 500 MiB with one file retained.

## Database and update
- Added migration `9c4e7a1d2f60` for admin hierarchy, per-admin template selection, per-user MTProto assignment, external resources, and admin-owned MTProto proxies.
- Registered all new API routers in the application router registry.

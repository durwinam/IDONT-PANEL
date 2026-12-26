# PasarGuardPro Panel 6.7.5-dev

- Fixed non-owner subscription output becoming empty after Host assignment rows were blanket-cleared during migration.
- Missing per-admin Host preference rows now inherit active Host visibility; explicit Owner unassignment and per-admin hidden Hosts remain enforced.
- Added a repair migration for existing databases affected by the blanket assignment reset.
- Empty subscription payloads now return a diagnostic HTTP 409 instead of a successful blank response.
- Added account-scoped subscription branding UI for non-owner admins and representatives.
- Kept the subscription-only second listener isolated from dashboard and management routes.

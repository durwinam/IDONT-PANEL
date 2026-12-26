# IDONT PANEL branding and feature update

- Unified the dashboard brand name and description in Persian, English, Chinese, and Russian.
- Replaced the old griffin logo assets with the supplied IDONT neon mark across dashboard favicon/logo variants.
- Changed the footer credit to localized `Developer: Durwinam` wording in all four locales.
- Added a selectable `VIP TEMPLATE` style preset with a dedicated premium surface treatment. Existing theme styles remain available.
- Confirmed the owner-only host assignment API and persisted `is_assigned` access boundary already exist in this source; added explicit localized owner-facing MYhost access copy. The backend already filters host APIs and subscription sharing using the owner assignment.

Compatibility note: internal PasarGuard executable names, database tables, API paths, and upstream dependency namespaces were intentionally not renamed.

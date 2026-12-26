# PasarGuardPro Panel 6.6.9-dev

## Navigation and account profile
- Added a dedicated **My Hosts** submenu entry. It opens the existing personal-host preference dialog directly, allowing an admin to rename, reorder, enable, and (for the Owner) assign hosts without changing canonical Host network settings.
- Added the admin account expiry date and remaining-days state to both expanded and compact profile menus. Unlimited/disabled expiry is shown explicitly.
- Added WARP Management to the Nodes submenu for admins with Node core-management permission.

## Network and subscription listener
- Moved Network & Subscription out of the Settings tab strip and into the Owner-only Settings sidebar submenu.
- Restricted the Network & Subscription page and its API endpoints to the Owner.
- Kept the independent subscription-only listener and its existing port validation, conflict detection, restart-required state, and subscription URL port rewriting.
- Corrected the Settings page heading when the hidden network route is open.

## Compatibility
- Preserved the original PasarGuard user configuration creation and retrieval flows.
- Preserved the separate Node service and MTProto sidecar architecture.
- WARP remains profile-scoped per Node; disabling a profile removes it from the generated Node runtime configuration on the next successful sync.

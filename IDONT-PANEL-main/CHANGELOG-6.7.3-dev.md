# PasarGuardPro 6.7.3-dev

## User speed-limit setting
- Added `speed_limit_mbps` to user create/edit API models and persistent user records.
- Added a per-user speed-limit field directly below username in the create/edit dialog.
- `0` means unlimited; positive values are stored in Mbps.
- Existing users receive a database default of `0` through a forward Alembic migration.
- Editing requests that omit the field do not reset an existing value.

## Compatibility scope
- No subscription generation, config generation, Host management, or Panel-to-Node synchronization logic was changed.
- The current Node/Xray traffic path does not implement per-user bandwidth shaping. This release stores and returns the configured value but does NOT enforce a real traffic cap yet.

### Host multiplier UI fix (6.7.6-dev)
- Keep the per-host multiplier field directly below the Xray subscription template selector in the create/edit dialog.
- Restore the saved multiplier when opening an existing host for editing instead of silently resetting it to `1.0`.
- Add localized Persian, English, Russian, and Chinese labels/help text. The existing Owner-only host create/update API authorization remains enforced.

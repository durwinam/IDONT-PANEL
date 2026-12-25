# PasarGuardPro Panel 6.7.7-dev — Build and Debug Report

- Source release metadata aligned to `6.7.7-dev` (application, release marker, installer, Compose default, package metadata).
- Host multiplier is positioned directly after the Xray template field and is rendered only when the authenticated admin's role is Owner.
- Host create/update endpoints are already guarded by `require_owner`; database CRUD serializes the multiplier on create and update, and the host response model exposes it.
- Existing Alembic migration `e7f1a9c4d2b6_add_host_multiplier.py` adds the persisted `hosts.multiplier` column with server default `1.0`.
- Frontend production build is not claimed unless Bun dependencies are available and the build completes.

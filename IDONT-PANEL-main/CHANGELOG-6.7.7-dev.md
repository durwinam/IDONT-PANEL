# PasarGuardPro Panel 6.7.7-dev

## Host multiplier and release consistency
- Align the application, dashboard, installer, Compose default image, and release metadata on `6.7.7-dev`.
- Keep the per-host multiplier field immediately below the Xray subscription-template selector in both create and edit forms.
- Render the multiplier control only for the Owner account; host create/update API routes remain Owner-protected server-side.
- Persist and restore each host's multiplier using the existing database column and Alembic migration.
- Keep the default multiplier at `1.0` and validate values in the range `(0, 1000]`.

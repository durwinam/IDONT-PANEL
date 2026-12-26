# PasarGuard Pro Panel 6.2.4-dev

## Installer fixes

- Fixed first-issuance ACME reload ordering: the certificate reload hook now safely skips only when the Panel Compose service/container has not been created yet. The initial Panel startup then consumes the installed certificate.
- Added a persistent, guarded `pasarguardpro-cert-reload` helper for future certificate renewals. It validates the Compose service and restarts the existing Panel container; real Docker/Compose errors remain visible.
- Added safe resume detection for the exact interrupted-bootstrap state produced when the previous installer stopped after copying the untouched `.env.example` seed and installing certificates, but before writing Compose. Existing data/certificates are retained; database files or partial Panel source prevent automatic resume.
- Removed forced ACME reissuance from routine installation, avoiding unnecessary certificate reissuance and rate-limit pressure.

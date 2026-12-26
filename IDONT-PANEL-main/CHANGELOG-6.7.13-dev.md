# PasarGuardPro Panel 6.7.13-dev

## Installer and SSL wizard alignment

- Fixed Clean Install behavior so `--yes` confirms destructive deletion only; it no longer silently selects HTTP/no-SSL or suppresses the SSL wizard.
- Clean Install always requests a fresh SSL choice unless an explicit SSL option is supplied.
- Non-interactive installs must explicitly provide `--ssl-domain`, `--ssl-ip`, or `--no-ssl`; no insecure TLS default is inferred.
- Aligned the interactive SSL menu and prompts with the pinned official PasarGuard installer workflow (domain, IP, custom certificate, or no SSL), including public IPv4 auto-detection and custom CA selection.
- Certificate storage now follows the official per-identity layout: `certs/<domain>/`, `certs/ip/`, and `certs/custom/`.
- `UVICORN_SSL_CERTFILE`, `UVICORN_SSL_KEYFILE`, and `UVICORN_SSL_CA_TYPE` are written to the Panel `.env` using the corresponding container paths.
- Panel listener remains explicitly bound to `0.0.0.0` in every mode as required by PasarGuardPro.
- Panel updater continues to preserve `.env`, certificate files, database, and persistent data; Node remains an independent service.

This release changes installer behavior only; it does not change Panel business logic or UI.

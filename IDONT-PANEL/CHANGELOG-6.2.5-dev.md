# PasarGuardPro 6.2.5-dev

- ACME's explicit `Domains not changed` / renewal-skip response is now treated as a reusable existing certificate, rather than aborting the installer. The installer continues to `--install-cert`; all unrelated ACME errors remain fatal.
- After ACME installation, the installer verifies that the full-chain certificate and private key exist, parse successfully, and contain a matching public key.
- The certificate files remain persisted under the host `$DATA_DIR/certs/` and are exposed inside the Panel container at `/var/lib/pasarguard/certs/`, matching the Panel's `UVICORN_SSL_CERTFILE` and `UVICORN_SSL_KEYFILE` settings.
- No Node source, Node service, or Node data path was changed.

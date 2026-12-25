# IDONT PANEL 0.6.1 — change package report

## Applied in this source package
- Community navigation: Telegram discussion link updated to `https://t.me/idontProjectGP`.
- GitHub navigation: label changed to `GitHub` in fa/en/zh/ru and target changed to `https://github.com/durwinam/IDONT-PANEL`.
- VIP TEMPLATE: dedicated midnight/amethyst/champagne palette for dark and light modes, animated ambient background, premium card/control surfaces, chart series palette, chart tooltip styling, and coordinated loading screen.
- Host CLI: canonical `idontpanel` command and `idont` alias added by the installer; legacy aliases are preserved when safe. CLI help identifies itself as `idontpanel cli`.
- Existing fast updater retained: stages the complete source, verifies staged integrity, reuses the dashboard bundle only when its source fingerprint is identical and the old bundle passes feature checks, builds with Docker BuildKit cache, recreates only the Panel service, checks runtime version/assets, and rolls back on failure. Database and Node are not restarted.

## Validation performed
- All four locale JSON files parse successfully.
- `bash -n install-pro-safe.sh` and `bash -n update.sh` pass.
- Python CLI files pass `py_compile`.

## Validation not performed
- A full Vite/Bun frontend build and Docker image build were not run in this environment because Bun/Docker and installed frontend dependencies are unavailable. This package must therefore be treated as source-validated, not as a successfully production-built image.

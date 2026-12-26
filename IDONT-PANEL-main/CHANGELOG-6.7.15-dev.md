# PasarGuardPro 6.7.15-dev

## Dashboard build optimization
- Replaced Monaco's aggregate package entrypoint with the editor API entrypoint.
- Registered the JSON language contribution explicitly, which is the language used by the desktop configuration editors.
- Kept Monaco and Ace behind the existing lazy-loaded editor component boundaries.
- Kept the existing fast esbuild minifier, BuildKit caches, and non-minifying Workbox service-worker build mode.
- No dashboard features, editor controls, PWA registration, offline shell, or runtime caching were intentionally removed.

## Compatibility and validation
- Panel version: 6.7.15-dev. Independent Node version remains 0.6.10-dev.
- Source-level checks and shell syntax checks are performed for this package.
- A Docker image build and live browser/editor regression test require a Docker-capable host and are not claimed here.

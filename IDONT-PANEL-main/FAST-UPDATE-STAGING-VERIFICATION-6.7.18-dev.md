# Fast Update staging verification — 6.7.18-dev

The previous updater counted all source files except a small subset, but rsync excluded additional deployment-state and generated paths (`.env`, `backups/`, `source/`, `.pytest_cache/`, `.ruff_cache/`, `*.pyc`). Comparing those unlike counts caused a false failure (release=61533, staged=61513) despite a valid staged tree.

The new verifier builds manifests for both source and stage using the same exclusions as rsync. It checks every relative path, symlink target, file size, and SHA-256 digest. Missing, unexpected, or modified entries fail closed before source activation. No deployment data is removed or overwritten by this validation.

Workbox's `maximumFileSizeToCacheInBytes` is raised to cover the editor engine bundle scan; the manifest transform continues to keep non-shell JavaScript out of install-time precache, and runtime caching remains enabled for lazy-loaded JS.

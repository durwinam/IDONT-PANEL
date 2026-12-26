# PasarGuardPro Fast Update (6.7.12-dev)

## What changed
- `update.sh` is now a dedicated source-only updater for an already-installed Compose deployment.
- `install.sh update` and the installed `pasarguardpro update` command delegate to the fast updater.
- New source is staged and validated while the current immutable Panel container continues serving requests.
- BuildKit builds only the Panel image; database and Node services are not recreated.
- The full persistent `DATA_DIR` tar archive and fresh-install/bootstrap path are removed from routine updates.
- If image build fails, the running Panel is left untouched and the previous source tree is restored.
- If Panel recreation or runtime verification fails, the previous image is retagged and rollback is attempted; previous source is restored.

## Update behavior
1. Validate the existing Compose deployment and release files.
2. Stage the new source into a temporary directory.
3. Atomically switch the build source and build the Panel image using existing BuildKit caches.
4. Recreate only `pasarguard` using `--no-deps`; database and Node remain running.
5. Verify container startup, backend version, and compiled dashboard.
6. Retain the previous source until verification succeeds.

## Important
- The first build after a Docker cache is lost can still take several minutes because the dashboard and Python environment must be built. Subsequent updates should reuse unchanged BuildKit layers and be substantially faster.
- The Panel container must be recreated to load a new immutable image. There will be a brief Panel API/dashboard interruption during that restart; active database and Node services are not restarted.
- Static shell and Python checks passed in the build environment. A live Docker build/update was not run here.

## Source synchronization guarantee
- The release is mirrored with `rsync -a --delete`: all shipped source files and dotfiles are added/updated, and files removed from the release are removed from the canonical source tree.
- Deployment-only files are excluded with root-anchored patterns, so nested directories or files named `source`, `.env`, or `backups` are not accidentally skipped.
- A staged-file count check runs before the live source switch.
- After successful health/version/dashboard checks, the globally installed `pasarguardpro` wrapper is refreshed from the new release.
- Docker BuildKit cache is retained; the updater does not force `--no-cache` or pull newer base images on every routine update.


## Build performance refinements
- Vite keeps application bundle minification on the fast esbuild path and skips the optional compressed-size reporting pass.
- Workbox no longer runs its additional Terser minification pass for the generated service worker by default; the application JavaScript/CSS bundles remain minified. Set `PASARGUARDPRO_SW_MINIFY=true` at build time to opt back into production-mode service-worker minification.
- Dockerfile uses BuildKit `COPY --link` for reusable/copy-on-write layers. Existing Bun and uv cache mounts remain enabled.
- These changes do not omit source files, disable dependency updates, or skip Panel image recreation. The updater still mirrors the full release tree with `rsync --delete` and builds the complete Panel image.

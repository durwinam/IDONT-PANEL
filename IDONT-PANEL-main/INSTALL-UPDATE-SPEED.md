# IDONT PANEL installation and update build paths

## Dashboard reuse during updates

The updater compares the complete dashboard source tree (excluding generated output and dependency/cache directories) between the installed release source and the incoming release.

- If dashboard source differs, the normal `Dockerfile` runs the locked Bun/Vite build and validates the required multiplier UI/localization markers.
- If dashboard source is identical, the updater copies `/code/dashboard/build` from the currently running Panel container, verifies the index and required Persian multiplier markers, and builds with `Dockerfile.prebuilt`. This avoids rerunning Bun/Vite while still rebuilding and validating the Python application image.
- If copying or validating the existing bundle fails, the updater safely falls back to the full dashboard build.

The current release archive does not contain a CI-generated dashboard bundle. Therefore a clean first installation still uses the normal source build unless a complete, validated `dashboard/build` artifact is included in the release package. The installer automatically selects `Dockerfile.prebuilt` only when that artifact is present and validated.

## Safety retained

The existing source staging checks, locked dependency installation, Alembic checks, runtime import check, container health checks, version checks, and rollback path remain enabled. The database and Node services are not recreated by the fast Panel updater.

## Verification boundary

Shell syntax and embedded Python syntax are checked when preparing this package. A full Docker image build, live installation, live migration, and Panel/Node runtime test require a Docker-enabled target environment and are not represented as completed here.

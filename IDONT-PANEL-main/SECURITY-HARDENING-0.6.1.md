# IDONT-PANEL Security Hardening

## Applied changes

- Pinned FastAPI to `0.163.2`, the first release containing the fix for GHSA-f56c-v883-vx8r.
- Pinned PyJWT to `2.15.1`, which includes the 2.15.0 nested-payload recursion handling fix and subsequent patch release.
- Updated both production Docker build paths (`Dockerfile` and `Dockerfile.prebuilt`) to refresh the lock for these exact pins before frozen installation. The refreshed lock is preserved across the later source COPY so the vulnerable lockfile cannot overwrite it.
- No application routes, JWT algorithms, database schema, inbound schema, or dashboard behavior were changed.

## Build-time lock refresh

The build stage runs:

```bash
uv lock --upgrade-package fastapi --upgrade-package pyjwt
uv sync --frozen --no-install-project --no-dev
```

This is intentional because the build environment has Python 3.14 and package-index access. The source ZIP also includes `scripts/refresh-security-lock.sh` for non-Docker deployments. The review container had Python 3.13 only and could not reach PyPI, so the refreshed `uv.lock` could not be generated and verified in this environment. The Docker build (or the refresh script on a Python 3.14 host) must complete successfully before deployment.

## Verification limits

- Python syntax compilation passed with Python 3.13.5.
- Full pytest suite and Docker image build were not run in this environment.
- A successful Docker build is required to verify dependency resolution and runtime imports.

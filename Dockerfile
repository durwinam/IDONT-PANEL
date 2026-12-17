# syntax=docker/dockerfile:1.7

ARG PYTHON_VERSION=3.14

# Build the React dashboard from the exact lockfile before assembling the
# Python application image. The official PasarGuard image receives this build
# artifact from CI; the source installer performs the same build locally.
FROM oven/bun:1.3.8 AS dashboard-builder
WORKDIR /dashboard
COPY --link dashboard/package.json dashboard/bun.lock ./
RUN --mount=type=cache,target=/root/.bun/install/cache \
    --mount=type=cache,target=/root/.cache/bun \
    bun install --frozen-lockfile
COPY --link dashboard/ ./
ENV VITE_BASE_API=/
# Validate the requested dashboard features in source before compilation.
RUN test -s ./src/features/hosts/dialogs/host-modal.tsx \
    && grep -q 'hostsDialog.multiplier' ./src/features/hosts/dialogs/host-modal.tsx \
    && grep -q 'styleVipTemplate' ./src/pages/_dashboard.settings.theme.tsx \
    && grep -q 'developerCredit' ./src/components/layout/footer.tsx \
    && test -s ./public/statics/favicon/idont-panel-logo.png
RUN --mount=type=cache,target=/root/.bun/install/cache \
    --mount=type=cache,target=/root/.cache/bun \
    bun run build && cp ./build/index.html ./build/404.html \
    && test -s ./build/index.html \
    && test -s ./build/statics/locales/fa.json \
    && grep -q '"multiplier"' ./build/statics/locales/fa.json \
    && grep -q '"styleVipTemplate"' ./build/statics/locales/en.json \
    && grep -q '"developerCredit"' ./build/statics/locales/en.json \
    && test -s ./build/statics/favicon/idont-panel-logo.png

FROM ghcr.io/astral-sh/uv:python${PYTHON_VERSION}-bookworm-slim AS python-builder
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc python3-dev libc6-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /build
# Refresh the two security-pinned Python packages and their lock metadata
# inside the build stage. The source lock may have been produced before the
# security advisory fixes were published. Exact pins keep this refresh repeatable.
COPY --link pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv lock --upgrade-package fastapi --upgrade-package pyjwt \
    && cp uv.lock /tmp/uv.lock.security-updated
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev
COPY --link . /build
COPY --link --from=dashboard-builder /dashboard/build /build/dashboard/build
RUN cp /tmp/uv.lock.security-updated /build/uv.lock && uv sync --frozen --no-dev
# Keep only the dashboard runtime package and compiled static assets in the
# final image. The source tree, locale inputs, tests and frontend toolchain are
# needed to build the dashboard, but are not read by the production server.
RUN rm -rf \
    /build/dashboard/src \
    /build/dashboard/public \
    /build/dashboard/node_modules \
    /build/dashboard/.vite \
    /build/dashboard/coverage \
    /build/.pytest_cache \
    /build/.ruff_cache \
    /build/__pycache__
# Fail the image build if the exact runtime import graph cannot initialize.
RUN test -s /build/app/models/__init__.py \
    && test -s /build/app/db/migrations/versions/1a9c7e4d2b60_add_node_heartbeat_telemetry.py \
    && .venv/bin/python -c "import httpx; from app.node.mtproto import mtproto_request; assert tuple(map(int, httpx.__version__.split('.')[:2])) >= (0, 28)" \
    && .venv/bin/python -m alembic heads \
    && .venv/bin/python -c "from pathlib import Path; p=Path('/build/app/db/migrations/versions/1a9c7e4d2b60_add_node_heartbeat_telemetry.py'); assert 'revision = \"1a9c7e4d2b60\"' in p.read_text(); p=Path('/build/app/db/migrations/versions/e31c7a9b5d42_add_admin_my_hosts_toggle.py'); assert 'revision = \"e31c7a9b5d42\"' in p.read_text(); from app.version import __version__; assert __version__ == Path('/build/IDONT_PANEL_VERSION').read_text().strip(), __version__; from app.models.admin import AdminDetails, AdminRoleData; AdminDetails(username='system', role=AdminRoleData(is_owner=True)); from app.app_factory import create_app; create_app()"

FROM python:${PYTHON_VERSION}-slim-bookworm
COPY --from=python-builder /build /code
WORKDIR /code
# Validate Alembic against the exact runtime configuration. The working
# directory and explicit config path prevent Alembic from loading an unrelated
# default config (or failing with a missing script_location).
RUN test -s /code/alembic.ini \
    && test -s /code/app/db/migrations/versions/1a9c7e4d2b60_add_node_heartbeat_telemetry.py \
    && /code/.venv/bin/python -m alembic -c /code/alembic.ini heads
ENV PATH="/code/.venv/bin:$PATH"
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY cli_wrapper.sh /usr/bin/pasarguard-cli
COPY tui_wrapper.sh /usr/bin/pasarguard-tui
COPY healthcheck.sh /code/healthcheck.sh
RUN chmod +x /usr/bin/pasarguard-cli /usr/bin/pasarguard-tui /code/healthcheck.sh /code/start.sh
# Tools for the in-panel backup and host checks. pg_dump must be at least as
# new as the server (PostgreSQL 17), so it comes from the official PGDG repo.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates postgresql-common iputils-ping mariadb-client \
    && /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y \
    && apt-get install -y --no-install-recommends postgresql-client-17 \
    && rm -rf /var/lib/apt/lists/*
ENV IDONT_PANEL_APP_DIR=/opt/idontpanel \
    IDONT_PANEL_DATA_DIR=/var/lib/pasarguard \
    IDONT_PANEL_BACKUP_DIR=/var/lib/pasarguard/backups
ENTRYPOINT ["/code/start.sh"]

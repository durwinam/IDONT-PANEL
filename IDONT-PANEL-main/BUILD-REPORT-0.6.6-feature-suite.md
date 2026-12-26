# Build / verification report — IDONT PANEL feature suite

## Included source changes

The package contains the full panel source tree with the feature-suite changes documented in `CHANGELOG-0.6.6-feature-suite.md`, including backend routers/models/CRUD/operations, dashboard pages/forms/sidebar entries, bundled subscription templates and previews, migration, and 500 MiB log rotation configuration.

## Checks completed in this build environment

- Python AST parse: 589 source files inspected; no syntax errors.
- Python compileall: passed for application and worker entrypoints.
- Docker Compose YAML parse: passed; `json-file` logging configured with `max-size=500m`, `max-file=1`.
- Subscription template checks: all 8 manifest entries resolve to a file, all 8 Jinja templates compile, and all referenced preview images exist.
- Migration graph static check: 186 revisions, no missing parents, one head (`9c4e7a1d2f60`).
- Router wiring check: external resources, operator MTProto, sub-operators, and subscription templates are registered.
- New static regression tests: `4 passed`.
- External resource schema spot-checks: valid VLESS and HTTPS subscription URLs accepted; HTTP subscriptions, loopback/private/metadata IPs, and JavaScript URLs rejected.

## Environment limitations

- Full application pytest collection could not run because this build container does not have `aiosqlite`; network access is unavailable to install missing packages. The first collection error is `ModuleNotFoundError: aiosqlite` while importing the app's SQLite test engine.
- Dashboard build/typecheck could not run because `dashboard/node_modules` is absent, Bun is not installed, and the available Node runtime is below the project's declared `>=22.18.0` requirement.
- Docker image build and live Node/MTProto integration tests could not run because Docker is not installed in this build container.
- Added a separate IDONT-NODE 0.2.2 patch under `integrations/IDONT-NODE-0.2.2/` for Node-local SSL certificate path discovery. It must be applied, built, and deployed to the Node repository/instances before the panel's remote-Node certificate toggle can use the Node's own environment.

## Live test expectations

Run this candidate on the dedicated test VPS first. Apply the included Node patch to `durwinam/IDONT-NODE`, build/deploy Node 0.2.2, and then verify Node-side MTProto runtime compatibility and TLS certificate path availability on each remote Node. The new remote TLS toggle calls the authenticated Node endpoint and uses paths returned by that Node's own environment; local cores continue using the panel's effective `UVICORN_SSL_CERTFILE` / `UVICORN_SSL_KEYFILE` paths.

This report distinguishes static/source checks from integration tests; it does not claim that a real VPS or remote Node has been exercised here.

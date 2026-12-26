# IDONT PANEL 0.6.1 — MTProto runtime dependency build note

## Root cause
`httpx>=0.28.1` was declared under the `dev` dependency group. The production Docker build runs `uv sync --frozen --no-dev`, so the package was omitted from the final image even though `app/node/mtproto.py` imports it at runtime.

## Changes
- Promoted `httpx>=0.28.1` to `[project].dependencies`.
- Removed it from `[dependency-groups].dev`.
- Updated the `uv.lock` project dependency and metadata sections. The already-locked `httpx==0.28.1` package and its transitive dependency records were retained.
- Added a production-image build assertion importing both `httpx` and `app.node.mtproto.mtproto_request`.

## Node audit
The supplied Node 0.2.1 source contains the authenticated MTProto management REST listener, the inbound/client endpoints, the multi-inbound manager, and installer logic for the pinned `mtg-multi` runtime. No Node source changes were necessary for the reported `ModuleNotFoundError`; that exception is raised inside the Panel container before a request can reach Node.

## Validation
- Python TOML parse and project/lock consistency checks: PASS.
- Panel install/update shell syntax (`bash -n`): PASS.
- Node install/update shell syntax (`bash -n`): PASS.
- Full Node Go tests: NOT RUN; this environment has Go 1.23.2 while the source requires Go 1.27.3.
- Full production Docker build: NOT RUN in this environment. The Dockerfile now fails early if `httpx` or the Panel MTProto client cannot be imported from the production virtual environment.

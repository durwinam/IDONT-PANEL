# Panel 6.7.3-dev Build / Source Audit

- Based on the supplied official `panel-main 4.zip` source.
- Includes prior Pro features and dual-listener implementation.
- Preserves the request-origin subscription port replacement fix from 6.7.0-dev.
- Adds targeted logs around manual single-config retrieval failures.
- Alembic migration graph audit: 177 revisions, one root, one head, no missing parent revisions.
- Python compile checks are required; full pytest/frontend build and live DB/HTTP tests are not claimed here.
- Node maintenance API compatibility depends on installing Node 0.6.7-dev alongside this Panel.

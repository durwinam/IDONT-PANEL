# Build report — PasarGuardPro Panel 6.7.1-dev

## Source changes
- Added subscription rendering failure diagnostics in `app/operation/subscription.py`; original exception semantics are preserved.
- Improved MTProto dashboard connectivity error visibility in `dashboard/src/features/nodes/dialogs/node-mtproto-dialog.tsx`.
- Retained the 6.7.0-dev dual-port URL fix and the existing official PasarGuard configuration retrieval flow.

## Validation
- Python `compileall` for the Panel application: PASS.
- Isolated network-listener behavior checks (request-origin port replacement and preservation of configured custom ports): PASS.
- `pytest` collection for `test_network_listener.py` and `test_subscription_config_cache.py`: BLOCKED because `aiosqlite` is not installed in this environment.
- Dashboard TypeScript typecheck: BLOCKED because required frontend packages (including React and TanStack Query) are missing from the installed `node_modules` tree.
- No live Panel database, subscription HTTP request, TLS/Node API connectivity, or browser runtime test was possible.

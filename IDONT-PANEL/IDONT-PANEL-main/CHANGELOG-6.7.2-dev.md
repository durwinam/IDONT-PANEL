# PasarGuardPro Panel 6.7.3-dev

- Retains the 6.7.0 request-origin subscription-port correction.
- Adds request-level diagnostics for manual single-configuration retrieval failures, including user, format, and admin identifiers while preserving the original exception behavior.
- Compatible with the Node 0.6.7-dev maintenance API update endpoint.
- No changes to official PasarGuard configuration generation or core user workflows.

## Important
The manual configuration log is diagnostic, not proof that every format works. A live database-backed test is still required.

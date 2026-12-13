# PasarGuardPro Panel 6.7.1-dev

- Preserve the official PasarGuard subscription/configuration generation path; add structured server-side diagnostics when rendering an individual or full subscription fails.
- Log user ID, username, format, inbound IDs, and admin ID for subscription-render failures while preserving the original exception and HTTP behavior.
- Improve MTProto management error visibility in the dashboard: show the actual API/TLS/authentication error instead of only a generic connectivity message.
- Keep the dual-listener URL behavior from 6.7.0-dev: request-derived origins use the active subscription listener port, while explicitly configured custom prefixes retain their ports.

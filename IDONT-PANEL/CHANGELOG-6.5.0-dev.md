# PasarGuardPro 6.5.0-dev

## Carried-forward Pro functionality
- Per-Node/per-Inbound policy controls: enablement, GB quota, usage coefficient and usage reset.
- Persistent per-Inbound traffic counters and usage history.
- Responsive usage meter in the Inbound policy view: total used versus quota, remaining volume, percentage for limited policies, and a fully filled animated alternate-color meter with localized Unlimited label for unlimited policies.
- Independent MTProto management through the Node's supervised `mtg` processes and authenticated API.
- WARP profile management.
- Per-admin host visibility/preferences with owner-side assignment controls.
- Separate Panel and Node source/install paths.
- ZIP-driven Panel update with preflight, local persistent-data snapshot, health check and rollback attempt.

## Important scope notes
- MTProto is a separate Node process and is not part of the Xray core process.
- The current MTG integration manages multiple independent `mtg` processes; it is not the upstream project renamed as `mtg-multi`.
- The optional secondary listener was originally a shared Panel entry point; the 6.6.5 follow-up replaces it with a subscription-only socket guard.
- Full container image build and live upgrade verification must be performed on a host with the required Docker, Python, Bun and Go toolchains.

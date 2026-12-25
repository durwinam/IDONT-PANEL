# PasarGuardPro Panel 6.7.4-dev

## Security and reliability remediation
- Failed-login notifications no longer include submitted passwords.
- Rollback validates and extracts persistent-data backups into staging before swapping directories; original data is retained after the swap for recovery.
- CORS defaults to same-origin; cross-origin dashboard origins must be explicitly configured.
- Inbound multiplier semantics are explicit: an explicitly configured inbound coefficient overrides the Node coefficient for that inbound; Node coefficient is fallback for unscoped traffic.
- Added regression coverage for Inbound 2.0 overriding Node 1.5.

## Scope note
This remediation build does not claim completion of the full approved feature roadmap.

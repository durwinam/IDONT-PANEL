# Build report — PasarGuardPro Panel 6.6.7-dev

## Changes
- Fixed Owner subscription visibility so newly created Hosts are available to Owner-owned users without requiring a stale per-admin preference row.
- Enforced both Owner assignment (`is_assigned`) and per-admin visibility (`is_enabled`) for non-Owner admin subscriptions.
- Fixed IP-only Host handling: a client-facing IP address is sufficient; Host header and SNI are not required for protocol/security modes that do not need them. Empty endpoints are rejected instead of emitting malformed proxy links.
- Subscription URLs now fall back to the incoming request's validated scheme/host when neither an admin sub-domain nor global URL prefix is configured. The active subscription-only port is applied to that absolute URL, including IPv6 authorities.
- Verified that the installer provisions the host-level `pasarguardpro` management wrapper used by Network Settings to restart the Compose stack.
- Added regression coverage for host visibility, IP-only links, request-origin URL generation, IPv6 authorities, and persistent listener settings.

## Validation
- Python `compileall`: passed.
- Isolated request-origin/IPv6 URL rewrite and persistent listener tests: passed.
- Isolated Owner/non-Owner host visibility policy tests: passed.
- IP-only Host validation and generated VLESS IP:port link test: passed.
- Uvicorn dual-socket smoke test: primary management route accepted, secondary management route rejected, secondary subscription and health routes accepted; generated origin used the secondary port.
- Bash syntax checks for installer, safe installer, updater, startup and healthcheck scripts: passed.
- All dashboard locale JSON files: parsed successfully.
- Focused pytest collection was attempted but blocked before test execution because the build environment lacks the locked `aiosqlite` dependency.
- Full dashboard build and production Docker build were not run in this environment.
- No live VPS, public firewall, certificate/SNI or remote Node integration test was performed.

## Operational notes
- The second subscription listener remains a separate TCP port in the same Panel process and uses the Panel's configured TLS certificate. It requires `UVICORN_WORKERS=1`, no UDS, and DEBUG/auto-reload disabled. A secondary-port bind conflict now falls back to the primary Panel listener and logs the error instead of crashing the whole Panel process.
- After saving the second port, restart the Panel stack with `sudo pasarguardpro restart`. Open the selected TCP port in both the VPS and provider firewalls.
- New subscription URLs use the active secondary port. Existing saved/copied links should be refreshed.
- For IP-only proxies, enter the actual client-reachable IP in the Host `Address` field. Host/SNI are optional only when the selected transport/security mode does not require them (for example, TLS/Reality may require valid server names).
- Non-Owner admins still only see Hosts explicitly assigned to them by the Owner; this is an intentional access boundary.

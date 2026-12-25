# PasarGuardPro Panel 6.7.0-dev

## Subscription listener URL correction
- Distinguish request-derived origins from explicitly configured subscription prefixes.
- When the subscription-only listener is active, replace the incoming request port for request-derived origins.
- Preserve explicit ports in configured global prefixes and admin subdomains (reverse-proxy/custom-port deployments).
- Keep IPv4, IPv6, scheme, path, query, and fragment handling in the URL helper.

## Preserved scope
- Existing PasarGuard core configuration and retrieval paths are retained; no speculative rewrite was made.
- Existing Pro features and separate Panel/Node service architecture are retained.

## Validation limits
- Isolated URL helper cases pass. Python compilation and shell syntax checks are required before release.
- Full pytest collection, dashboard production build, Go build, and live Panel/Node tests are not confirmed in this environment.

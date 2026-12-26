# PasarGuardPro Panel 6.6.7-dev

- Fixed Owner subscription host visibility for newly created Hosts and enforced `is_enabled` for assigned admin Hosts.
- Fixed IP-only Host endpoint validation and prevented invalid empty-address proxy links. Host/SNI remain optional when the selected protocol/security mode permits it.
- Added validated request-origin fallback for subscription URLs when no global or admin URL prefix is configured; the active subscription-only port is applied to that origin.
- Made secondary-port bind failures fall back to the primary Panel listener with an explicit log error instead of terminating the whole Panel service.
- Added regression tests for host visibility, IP-only links, request-origin URL generation, IPv6 authorities, and persistent listener settings.

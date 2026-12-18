# NeoExit integration

IDONT PANEL installs and updates the **official NeoExit release on the Panel host** during successful Panel installation and update. The integration does not copy, patch, modify, or redistribute NeoExit source or binaries; it downloads the official installer from `neoauroraproject/neoexit` and runs it in non-interactive `--upgrade` mode, which preserves the service's existing configuration. NeoExit remains a separately licensed service.

The managed service runs on the Panel host, not automatically on remote Nodes. NeoExit defaults to a loopback-only listener. For a remote Xray Node, configure an authenticated listener on a private interface using NeoExit-supported settings, confirm that it is reachable from the Panel API and Node, and firewall it to only those Node IPs. Do not expose an unauthenticated SOCKS listener publicly. `127.0.0.1` is not reachable across Docker or remote-host boundaries.

## Configure

1. Confirm the Panel install/update log reports that the official NeoExit installer completed.
2. Check `systemctl status neoexit` on the Panel host.
3. Read `/var/lib/idontpanel/neoexit-install-status.json` for the latest machine-readable status and `/var/log/idont-panel/operations/neoexit-*.log` for details.
4. In IDONT PANEL, open **NeoExit Outbound**.
5. Enter the SOCKS host/port as reachable from the Panel API and Xray Node, optional SOCKS credentials, a unique outbound tag, and the exact inbound tags to route. For remote Nodes, use a private address of the Panel host rather than `127.0.0.1`.
6. Apply. The API performs a TCP reachability check, validates that the core is Xray, checks the inbound tags, updates/adds a SOCKS outbound, and adds a routing rule after leading block rules.
7. Check the returned live-update status. If it says the update was saved but not applied live, restart the affected Node/Core using the existing Node management controls.

## Safety and scope

- The installer/update hook is deliberately isolated in `scripts/neoexit-auto.sh`. It invokes only the official upstream installer and is non-fatal to the Panel deployment: failures are recorded but do not roll back an otherwise healthy Panel. The main deployment flow is not rewritten.
- It does not promise that AI providers will accept an account or IP. Provider availability and terms can change.
- Use a unique outbound tag. An existing tag owned by a non-SOCKS outbound is rejected rather than overwritten.
- The selected inbound tags are routed to the configured NeoExit SOCKS listener. Existing leading block rules are preserved.
- Ensure the SOCKS listener is firewalled and authenticated if it is reachable beyond localhost.

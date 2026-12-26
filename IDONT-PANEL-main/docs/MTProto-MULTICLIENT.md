# Multi-client MTProto Inbounds

The Node MTProto dialog now contains two separate management sections:

1. **Multi-client Inbounds**: one listener and one `mtg-multi` process per inbound, with multiple named client secrets sharing that port.
2. **Configured proxies**: the existing legacy one-secret `mtg` processes. Existing entries are not deleted or migrated automatically.

Each client can have its own Telegram secret/link, enable state, data quota, quota reset policy (`none` or `monthly`), expiry date (`YYYY-MM-DD` or RFC3339), and quota reset action. The Node persists usage state under its generated data directory. Live statistics are read from the local-only `mtg-multi` management API and are not exposed directly to the public network.

Create an inbound first, then add its first client. The first client activates the inbound. Stop/start, edit, test, and delete actions are available on the inbound. The listener port must be reachable from Telegram clients; the management API remains bound to `127.0.0.1` with a generated bearer token.

The Panel talks to the Node over the existing authenticated TLS management channel. Do not expose the `mtg-multi` local management port in the firewall.

## Panel/Node management API paths

The existing TLS + Node API-key channel carries these routes:

- `GET/POST /mtproto/inbounds`
- `GET/PUT/DELETE /mtproto/inbounds/{inboundId}`
- `POST /mtproto/inbounds/{inboundId}/clients`
- `PUT/DELETE /mtproto/inbounds/{inboundId}/clients/{clientId}`
- `PUT /mtproto/inbounds/{inboundId}/clients/{clientId}/enabled`
- `POST /mtproto/inbounds/{inboundId}/clients/{clientId}/reset-quota`
- `GET /mtproto/inbounds/{inboundId}/stats`
- `POST /mtproto/inbounds/{inboundId}/test`

## Acceptance test on a staging Node

1. Update/install the Node and confirm `/usr/local/bin/mtg-multi version` reports a version.
2. In the Panel, open the Node's Telegram MTProto dialog and create an Inbound on a free TCP port.
3. Add two clients to the same Inbound. Confirm both get different secrets and both links use the same host and port.
4. Scan each QR code or open each Telegram link on a test client. Confirm both clients connect.
5. Set a small quota for one client, generate traffic, and confirm its usage appears under Stats. Confirm the other client remains unaffected.
6. Disable one client and confirm new connections using its link are rejected while the other client still works. Re-enable it.
7. Set an expiry in the past and confirm that client is rejected; set a future date to restore it.
8. Reset its quota and confirm usage returns to zero.
9. Restart the Node service and confirm Inbound/Client metadata and quota usage remain present.
10. Run Test on the Inbound and review `mtg-multi doctor` output.

Perform the first test on a staging Node, not a production listener/port. The Panel/Node source integration is not a substitute for validating reachability, firewall rules, DNS, and the fronting domain on the actual server.

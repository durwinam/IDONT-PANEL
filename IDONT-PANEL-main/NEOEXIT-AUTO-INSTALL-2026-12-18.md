# NeoExit automatic installation/update integration

- Successful fresh IDONT PANEL installation invokes `scripts/neoexit-auto.sh install`.
- Successful IDONT PANEL update invokes `scripts/neoexit-auto.sh update` only after the Panel health, runtime version and dashboard bundle checks pass.
- The helper downloads the official NeoExit installer from `raw.githubusercontent.com/neoauroraproject/neoexit/main/install.sh`, checks its expected repository identity and shell syntax, then runs the upstream `--upgrade` path. The upstream installer downloads official release binaries and verifies `SHA256SUMS` when supplied by upstream.
- NeoExit is not vendored, patched, modified or redistributed. Its separate license is respected.
- Failures are non-fatal to IDONT PANEL deployment and recorded in `/var/lib/idontpanel/neoexit-install-status.json` and `/var/log/idont-panel/operations/neoexit-*.log`.
- `NEOEXIT_AUTO_INSTALL=0` disables the hook.
- This installs NeoExit on the Panel host. It does not remotely install it on Nodes. Remote Xray Nodes must be able to reach the Panel host's SOCKS listener through a private/firewalled network path. The existing Node RPC does not expose a safe remote OS package-install facility, so no remote shell execution has been added.

# Inbound usage 0 B fix
- Root cause: Node forced `policy.system.statsInboundUplink/Downlink = false`, so Xray never created `inbound>>>tag>>>traffic>>>*` counters and every inbound stayed at 0 B.
- Node: `checkPolicy()` now always enables inbound + outbound stats (+ Go regression test).
- Panel: runtime config sent to Xray nodes forces the same flags, so OLD Node builds are fixed after a Panel update + node reconnect/restart (no Node upgrade required).
- Panel: user-usage coefficient handling never drops read traffic (counters are read with reset=True): invalid/undecodable multipliers fall back to the Node rate, >1000 is clamped.
- Panel: creating a policy row seeds `used_bytes` from existing history instead of 0.
- Panel: adding/editing a node whose self-signed certificate does not cover its address now fails immediately with the certificate SAN list and the fix command, instead of a vague "certificate invalid" connection error.

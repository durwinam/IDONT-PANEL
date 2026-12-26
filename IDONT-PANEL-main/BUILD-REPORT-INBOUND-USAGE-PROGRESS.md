# IDONT-PANEL 0.6.1 — Inbound usage progress UI build report

## Implemented in this package
- Added a per-Inbound usage display directly beneath each Inbound tag in the Core Editor list.
- Resolves the Node assigned to the current Core (`core_config_id`; legacy null assignment maps to Core 1, matching the backend policy API).
- Reads the existing authenticated `/api/node/{node_id}/inbounds/policies` endpoint; no client-side mock values or fabricated history are used.
- Displays persisted `used_bytes` against that exact inbound's `quota_bytes`, with a smoothly animated progress fill.
- Unlimited quota is displayed as `∞ · نامحدود`; no misleading percentage is computed for unlimited inbounds.
- Refreshes policy/usage values every 15 seconds while the editor is open.
- Shows a pending-sync hint when the backend reports `sync_pending`.
- Clarified the user speed-limit form: current Node/Xray runtime does not enforce the stored `speed_limit_mbps` value. The UI now explicitly warns that this setting is not currently an effective traffic cap.

## Existing backend behavior verified in source
- Panel has persistent `NodeInboundUsage` history and `NodeInboundCounterSnapshot` cumulative-counter state.
- Collector queries Xray inbound stats with `reset=False`, computes deltas, persists history, and updates the per-node/per-tag policy usage counter.
- The policy API returns one record for each inbound tag in the assigned core, including exact quota and persisted used bytes.

## Not implemented / blocking gap
**Real per-user speed limiting is NOT implemented by this package.** The current Node starts an external Xray executable as a separate process. `speed_limit_mbps` exists in the Panel DB/API, but the Node `common.User` protobuf and Node runtime do not propagate or enforce it. Xray's normal user policy settings are not a bandwidth token-bucket limiter. A reliable fix requires a custom Xray-core runtime (or equivalent dataplane enforcement integrated with Xray's per-user identity) and packaging/deployment changes so the Node actually runs that runtime. Applying Linux `tc` to the whole Node or guessing by source IP would not provide correct per-user shaping and is deliberately not used.

The Node source archive used for review is the 0.2.1 / 0.6.10-dev source tree. It does not contain the Xray-core source/fork or a patched Xray binary. Therefore this package does not claim that a 10 Mbps or 10 MB/s setting will constrain a speed test.

## Validation
- Python `compileall` for the Panel `app` package: passed.
- ZIP integrity (`ZipFile.testzip`): passed after packaging.
- Frontend TypeScript/Vite production build: not run; dashboard dependencies (`node_modules`) are not present in this environment.
- Live Panel↔Node↔Xray integration and browser verification: not run; no live deployment is connected.
- No Node source changes were made because the required Xray dataplane implementation is absent from the supplied Node source tree.

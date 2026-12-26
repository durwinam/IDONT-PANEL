# Inbound traffic repair — 2026-12-13

- Node now enables Xray inbound uplink/downlink counters for both newly created and pre-existing Policy.System configurations, preserving unrelated policy fields.
- Panel API now returns accumulated NodeInboundUsage history for inbounds without a policy row; explicit policy used_bytes remains authoritative to preserve quota reset semantics.
- Inbound list meters display unlimited as a full green/blue theme-aligned bar, transition through colors as usage rises, and turn amber when the quota is exhausted.
- Existing duplicate `$fetch` import in the inbound editor was removed.

Validation: source changes and focused Go regression tests added. Full Go/Python/TypeScript builds and live Xray/VPS traffic tests require the target build environment and are not claimed here.

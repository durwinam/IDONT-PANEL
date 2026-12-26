# 0.6.2 — MTProto proxies with volume, expiry and QR
- Backend: /api/node/{id}/mtproto/simple-proxies (GET list with usage+links, POST create, PUT /{inbound}/limits).
- A simple proxy = one MTProto inbound + one client; Node enforces quota/expiry. Create rolls back on failure.
- UI: new "Proxies with volume & expiry" section (volume+unit, expiry date, monthly reset, usage bar, days left, QR, t.me/tg links, start/stop, reset usage, delete).
- Legacy single proxies now show a QR code (Node cannot enforce limits for them).

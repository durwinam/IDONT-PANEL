# PasarGuardPro 6.6.8-dev

- Keep the original PasarGuard Create Configuration / Get Configuration flows unchanged; MTProto proxy management remains a separate Node-managed service.
- Restore the original PasarGuard Host address validation and Host editor presentation/behavior.
- Restrict canonical Host creation, editing, and deletion to the Owner. Non-owner admins can only list/read Hosts explicitly assigned to them and can customize their own subscription display name/order.
- Add a migration that clears legacy implicit all-host assignments for non-owner admins; the Owner must explicitly assign each Host.
- Keep per-admin subscription visibility, display-name overrides, and ordering isolated from canonical Host transport/security settings.

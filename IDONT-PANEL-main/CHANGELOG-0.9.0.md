## 0.9.0
- Accounting (Finance): sub-menu (Overview / Sales / Costs / Pricing), language-aware calendar (Jalali for Persian) via the shared DatePicker, new charts (revenue/cost/cumulative profit, costs by category donut, daily sold volume, cost-coverage gauge), full fa/en/ru/zh translations.
- Bulk user delete: stale/missing ids are skipped instead of failing the whole batch; chunked deletes with per-user fallback; node-sync/notification errors can no longer abort a delete; UI refreshes the list after delete.
- Network Overview: fixed wrong Nodes URL (/api/node/nodes -> /api/nodes) that caused "Could not load Node topology".
- API: trailing-slash tolerant /api routes (fixes HTTP 405 on POST /api/admin/token/ from bots behind a path prefix); /api/groups/simple no longer returns 500 (safe fallback + logging).
- Updater: new scripts/infra-repair.sh runs after a verified update (docker enabled, services up, restart policy, missing .env keys, health wait, safe prune).
- Updater: Compose repair no longer replaces the installed Compose with the panel-only canonical file; database services (timescaledb/pgbouncer/pgadmin) and their networks/volumes are preserved (scripts/compose_preserve.py). Dashboard build gets temporary swap on low-RAM hosts.
- Fix: bulk delete confirmation dialog closed on first click (Radix AlertDialogAction) so nothing was deleted; now runs after the final confirmation. New 'IDONT Aurora' theme style (Settings > Theme > Style) with glass boxes and glowing charts; distinct icons for Finance sub-menu.
- Default theme style is now IDONT Aurora for new/reset users (saved choices are kept).
- Default subscription page (IDONT Classic / original) redesigned: glass cards, gradient header, usage bar, responsive app cards, polished QR popup, light/dark.

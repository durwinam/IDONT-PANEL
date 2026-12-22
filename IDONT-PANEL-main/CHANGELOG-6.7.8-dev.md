# PasarGuardPro Panel 6.7.8-dev

## Host multiplier delivery and update verification
- Keep the per-Host multiplier directly below the Xray subscription-template selector in create and edit forms.
- Use the shared Owner RBAC helper for UI visibility; the API continues to enforce Owner-only create/update.
- Preserve the existing database column and Alembic migration; add API regression coverage for create, update and read-back.
- Make the Docker build fail if the compiled dashboard omits the multiplier control or Persian locale key.
- Force-recreate the Panel container after a successful local-source image build.
- Verify installed source version, running backend version and compiled dashboard contents after update.
- Report database migration progress explicitly at container startup.

## Subscription behavior
- Preserve the Pro subscription pipeline, per-admin Host visibility, subscription port handling, diagnostics and cache invalidation.
- Keep the upstream Xray subscription builder behavior unchanged; the upstream and Pro Xray builder sources were identical in the reviewed source pair.

- Fixed ZIP update dispatch/build context so Docker builds the newly staged
  `source/` tree instead of stale files at the application root.
- Update now validates the staged source, updates the release image tag,
  builds with BuildKit caches, and force-recreates only the Panel service.
- Update completion now requires a healthy container plus matching live
  backend version and compiled Host multiplier dashboard bundle.

## 6.7.9-dev — Update and restart reliability

- Repaired source-context selection, BuildKit rebuild, forced Panel recreation, and live-version verification.

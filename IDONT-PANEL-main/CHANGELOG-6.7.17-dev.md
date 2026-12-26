# PasarGuardPro 6.7.17-dev

- Fixed dashboard image build failure caused by Workbox's 2 MiB precache limit: large Monaco and Ace lazy-loaded bundles are excluded from install-time precache and remain runtime-cached on first request.
- Preserved locally-added dashboard public static assets (SVG/images) during source updates. New release assets take precedence on filename collisions.
- Synchronized Panel version metadata to 6.7.17-dev, including both release markers consumed by the updater.

Validation: source/config assertions and shell syntax checks are run during packaging. A real Bun/Docker image build and VPS deployment are not claimed unless performed separately.

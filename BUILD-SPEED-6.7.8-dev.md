# Build speed improvements

- Enable BuildKit cache mounts for Bun's package download/install cache.
- Keep the dashboard dependency-install layer reusable while the lockfile is unchanged.
- Replace broad `ADD . /build` with `COPY . /build` and trim Docker build context with additional ignore rules.
- Keep Docker's normal layer cache enabled; no `--no-cache` is used.
- Existing release image is reused when present; a new version image is built only when it is absent.
- First build still has to compile the dashboard. Subsequent builds with unchanged dashboard inputs reuse the dashboard layer; dependency downloads are cached across builds.

- Fix dashboard verification to search recursively under `build/`, rather
  than assuming a `build/assets` directory; current output uses `build/statics`.
- Apply the same recursive dashboard-bundle verification to the updater.
- Do not skip a local source build merely because an old image with the same
  tag exists. BuildKit still reuses unchanged layers safely.

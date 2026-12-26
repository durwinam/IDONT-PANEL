# Smart APT refresh behavior

The clean installer and its safe installation engine now avoid unconditional `apt-get update` calls.

- Debian/Ubuntu APT list files are checked for freshness (default maximum age: 240 minutes).
- Fresh metadata is reused without prompting or refreshing.
- Missing/stale metadata triggers an optional interactive prompt. Declining does not stop installation; package installation is attempted with the existing metadata.
- If a required package install fails, the installer offers to refresh APT metadata and retry once.
- In non-interactive execution, optional refresh is skipped; required package installation is still attempted and a genuine package-install failure remains fatal.
- `IDONT_APT_METADATA_MAX_AGE_MINUTES` can override the default freshness window.

This optimization affects host package metadata only. Dockerfile `RUN apt-get update` commands inside image builds are intentionally unchanged.

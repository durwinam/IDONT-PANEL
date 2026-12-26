# PasarGuardPro 6.7.18-dev

- Fixed Fast Update staging verification: compare the staged tree against the exact rsync exclusion policy using relative paths, symlink targets, file sizes, and SHA-256 hashes.
- Removed the invalid assumption that staged file count must be greater than the release count; deployment state and generated/cache files are intentionally excluded.
- Increased the Workbox scan size ceiling for large lazy-loaded editor bundles; JavaScript chunks outside the application shell remain excluded from install-time precache and are cached at runtime.
- Preserved locally added dashboard static assets while allowing same-path files shipped in a new release to take precedence.

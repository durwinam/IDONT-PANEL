# IDONT-PANEL 0.6.1 — ZIP-first Clean Install

## Change
- Clean Install (`--clean-install`) now always uses the source tree extracted from the current ZIP.
- GitHub repository checks and GitHub Release publication are not prerequisites for Clean Install.
- Added `--local-source` and `IDONTPANEL_LOCAL_SOURCE=1` to skip optional GitHub synchronization for other install/update invocations.
- Clean Install validates the required local source files before asking for destructive confirmation. An incomplete ZIP is rejected before any existing Panel data can be removed.
- The safe installer still builds from the supplied local source directory; the Panel application version remains `0.6.1` and Panel functionality is unchanged.

## Validation
- `bash -n install.sh` passed.
- `bash -n install-pro-safe.sh` passed.
- Local-source help smoke test passed without a GitHub check.
- Clean-install smoke test confirmed GitHub was skipped, local source preflight passed, and declining destructive confirmation removed no files.

## Not claimed
- No live VPS installation or deployment was performed in this build environment.

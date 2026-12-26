IDONT PANEL — GitHub one-line installer documentation fix

Run Apply-GitHub-OneLine-Installer-Docs.ps1 from the root of your existing
IDONT-PANEL repository. It updates the English, Persian, Russian, Chinese,
and installation reference documentation.

The script:
- Replaces the multi-step codeload download instructions with the direct
  GitHub raw install.sh bootstrap command.
- Rewrites the five normal-install database examples.
- Preserves optional trailing flags such as SSL and port options.
- Creates a .before-github-bootstrap.bak backup beside each changed file.
- Does not change install.sh logic, install-pro-safe.sh, database code,
  application code, or runtime settings.

After running it, inspect the changes with:
  git diff --check
  git diff -- README.md README-fa.md README-ru.md README-zh-cn.md INSTALLATION.md

Then stage and commit only the documentation files.

Important: --clean-install is intentionally separate. The installer skips
GitHub source synchronization for this destructive mode and requires a full
locally extracted source tree.

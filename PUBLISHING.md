# Publishing IDONT PANEL 0.6.1 to GitHub

The release ZIP has the project files directly at its root. The GitHub repository must therefore contain `install.sh`, `update.sh`, `Dockerfile`, `uv.lock`, `app/`, `dashboard/`, `scripts/`, `tests/`, and the README files directly in the repository root—not inside an extra nested project folder.

## Windows PowerShell workflow

1. Extract the release ZIP.
2. Open PowerShell in the extracted directory (the directory containing `install.sh`, `app`, and `dashboard`).
3. Review `.gitignore` and make sure no `.env`, private key, production backup, database dump, token, or credential file is staged.
4. Run:

```powershell
.\PUBLISH-TO-GITHUB.ps1
```

The script sets `origin` to `https://github.com/durwinam/IDONT-PANEL.git`, stages the source, displays the staged changes, and asks before committing and pushing `main`.

## If the local repository already exists

Open CMD or PowerShell in the existing clone folder, for example:

```cmd
cd /d "%USERPROFILE%\Downloads\IDONT-PANEL"
git status
```

Copy the contents of the extracted release folder into this repository root (do not copy a nested parent folder and do not overwrite `.git`). Then run:

```cmd
git add -A
git status
git diff --cached --check
```

Review the staged file list carefully. Continue only after confirming that no secrets, `.env`, private keys, database dumps, backups, or local runtime data are staged.

```cmd
git commit -m "Release IDONT PANEL v0.6.1 with multilingual documentation"
git push origin main
```

If Git says there is nothing to commit, inspect `git status`; do not create an empty commit.

## Create the version tag after the main push succeeds

```cmd
git tag -a v0.6.1 -m "IDONT PANEL v0.6.1"
git push origin v0.6.1
```

Do not create/push the tag until the complete source has been pushed successfully.

## Verify the published tree

Open:

- https://github.com/durwinam/IDONT-PANEL
- https://github.com/durwinam/IDONT-PANEL/blob/main/install.sh
- https://github.com/durwinam/IDONT-PANEL/blob/main/README.md
- https://github.com/durwinam/IDONT-PANEL/blob/main/README-fa.md

The repository root should show the source files and directories, not only README.md.

## GitHub Release

After the tag exists, create a release from `v0.6.1`:

- Tag: `v0.6.1`
- Release title: `IDONT PANEL v0.6.1 — VIP PRO`
- Suggested notes: see `CHANGELOG-0.6.1.md` and `IDONT-RELEASE-INFO.md`.

A GitHub Release is separate from pushing the `main` branch and creating the tag.

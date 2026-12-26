# Publishing IDONT-PANEL 0.6.1 to GitHub

This prepared source archive is laid out with the application files at the repository root.

## Windows PowerShell

1. Extract the ZIP.
2. Open PowerShell in the extracted folder (the folder containing `install.sh`, `app/`, and `dashboard/`).
3. Run:

```powershell
.\PUBLISH-TO-GITHUB.ps1
```

The script initializes Git if needed, sets `origin` to `https://github.com/durwinam/IDONT-PANEL.git`, stages the source, shows the staged changes, then asks before committing and pushing `main`. GitHub authentication may open a browser prompt.

## Manual commands

```powershell
git init
git branch -M main
git remote add origin https://github.com/durwinam/IDONT-PANEL.git
git add -A
git status
git commit -m "Publish IDONT PANEL 0.6.1 VIP PRO source"
git push -u origin main
```

If `origin` already exists, use `git remote set-url origin https://github.com/durwinam/IDONT-PANEL.git` instead of `git remote add origin`.

## Exclusions

Python bytecode/cache directories, virtual environments, node_modules, Git metadata, log files and local `.env` files are excluded. `.env.example`, source code, tests, dashboard, migrations, docs, installer scripts, lockfiles and CI configuration are retained.

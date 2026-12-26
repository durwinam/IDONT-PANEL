$ErrorActionPreference = "Stop"
$repo = "https://github.com/durwinam/IDONT-PANEL.git"

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
  throw "Git is not installed. Install Git for Windows, then reopen PowerShell."
}

# Ensure this is the extracted project root (install.sh and app/ must be here).
if (-not (Test-Path ".\install.sh") -or -not (Test-Path ".\app") -or -not (Test-Path ".\dashboard")) {
  throw "Run this script from the extracted IDONT-PANEL project root."
}

if (-not (Test-Path ".git")) { git init }
git branch -M main

$existingRemote = git remote get-url origin 2>$null
if ($LASTEXITCODE -eq 0) {
  if ($existingRemote -ne $repo) { git remote set-url origin $repo }
} else {
  git remote add origin $repo
}

git add -A
git status --short
Write-Host "Review the staged files above. If they look correct, press Enter to commit and push; Ctrl+C cancels."
Read-Host
git commit -m "Publish IDONT PANEL 0.6.1 VIP PRO source"
git push -u origin main

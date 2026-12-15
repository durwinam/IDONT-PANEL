<p align="center">
  <img src="dashboard/public/statics/favicon/idont-panel-logo.png" alt="IDONT PANEL logo" width="148">
</p>

<h1 align="center">🚀 IDONT PANEL</h1>
<p align="center"><strong>Professional proxy infrastructure and multi-node management</strong></p>
<p align="center">
  <a href="./README.md">🇬🇧 English</a> ·
  <a href="./README-fa.md">🇮🇷 فارسی</a> ·
  <a href="./README-zh-cn.md">🇨🇳 简体中文</a> ·
  <a href="./README-ru.md">🇷🇺 Русский</a>
</p>
<p align="center">
  <a href="https://github.com/durwinam/IDONT-PANEL"><img src="https://img.shields.io/badge/GitHub-IDONT--PANEL-181717?style=flat-square&logo=github" alt="GitHub"></a>
  <img src="https://img.shields.io/badge/Version-0.6.8-2563eb?style=flat-square" alt="Version 0.6.8">
  <img src="https://img.shields.io/badge/License-see%20LICENSE-lightgrey?style=flat-square" alt="License">
  <a href="https://t.me/idontProjectGP"><img src="https://img.shields.io/badge/Telegram-Community-26A5E4?style=flat-square&logo=telegram" alt="Telegram"></a>
</p>

---

## Overview

**IDONT PANEL** is a web-based control panel for managing proxy users, inbounds, nodes and subscription delivery. It combines a Python backend, a React dashboard, database migrations, a command-line interface and a dedicated installer in one source repository. IDONT NODE is distributed and installed separately.

## Highlights

- **Multi-node operations:** manage connected nodes from one Panel and work with node-level resources.
- **Inbound and traffic visibility:** inspect inbound usage and traffic statistics, including upload/download accounting and configurable billing multipliers.
- **User and subscription management:** manage users, quotas, expiry dates, subscription links and QR codes.
- **Multi-admin access control:** role-based permissions (RBAC), allowed-group scoping and localized administration.
- **My Hosts:** the Owner can assign personal hosts to administrators; the per-admin setting controls whether the My Hosts feature is available.
- **Telegram MTProto tools:** manage multiple MTProto clients with individual links/QR codes, status, quota, expiry and traffic controls.
- **WARP profile management:** manage configured WARP profiles through the Panel/Node integration.
- **VIP TEMPLATE:** a Graphite & Coral visual theme, alongside the other available appearance options.
- **Operational tooling:** CLI commands, health checks, Docker Compose deployment, backup-aware installation/update flows and four dashboard locales.

The exact capabilities available in a deployment depend on its connected nodes, enabled settings and configured protocols.

## Installation

The commands below retrieve the **Panel source archive from this repository** (`durwinam/IDONT-PANEL`). The installer then builds the Panel from that source. The installer also uses pinned shared installation components and Compose templates from the upstream PasarGuard scripts project; these are supporting installer dependencies, not the Panel source repository.

### Install the latest `main` branch

Run this block on a supported Linux server with internet access:

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```

The installer presents its setup choices, validates the source and dependencies, configures the selected database and deploys the Panel with Docker Compose. The default installation paths are `/opt/idontpanel` for the application and `/var/lib/idontpanel` for persistent data. The Panel listens on port `8000` by default unless another port is selected.

### Choose a database

Use one of the supported database engines:

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database sqlite
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mysql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mariadb
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database postgresql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```

For the GitHub download workflow, first download and extract the repository archive as shown above, then run the selected command from the extracted source directory. **TimescaleDB** can be selected for deployments that store time-series traffic data; SQLite is also available for lightweight setups.

### SSL, ports and paths

The installer supports these options:

```bash
# Let the installer configure SSL interactively
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl

# Use a domain for the certificate
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-domain panel.example.com

# Use an IP address for the certificate
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-ip 203.0.113.10

# Disable SSL (for controlled testing or a reverse-proxy setup)
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --no-ssl

# Set the Panel port and an additional subscription TCP port
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --port 8000 --subscription-port 2096

# Override application and persistent-data locations
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
  --app-dir /opt/idontpanel --data-dir /var/lib/idontpanel
```

Replace example domains and IP addresses with your own values. The subscription port must be different from the primary Panel port.

### Clean installation — destructive

`--clean-install` is for a deliberate fresh deployment. It removes the existing Panel installation data, including its environment file, database and persistent Panel files, after the installer's confirmation flow. **It can permanently delete users, settings and certificates stored in Panel data.** Back up and verify your data before using it.

```bash
sudo bash install.sh --local-source --clean-install --database timescaledb
```

Do not use this command as a routine update.

## Update an existing installation

After installation, use the installed management command:

```bash
sudo idontpanel status
sudo idontpanel update
sudo idontpanel logs
sudo idontpanel restart
sudo idontpanel cli generate-temp-key
```

The updater checks the repository's `main` branch for a complete source tree and uses it when available; otherwise it can fall back to the bundled source. The update flow includes preflight checks and rollback protections. Keep a verified backup of the database, `.env`, encryption key and persistent data before updating. IDONT NODE is managed separately and is not updated by the Panel updater.

## First owner account

Generate a one-time setup key:

```bash
sudo idontpanel cli generate-temp-key
```

Open the Panel dashboard, enter the one-time key and follow the owner-account setup flow. Treat the key as a secret and do not publish it.

## Accessing the dashboard

With a domain and SSL configured, open:

```text
https://YOUR_DOMAIN:8000/dashboard/
```

For temporary SSH-only access, forward the Panel port:

```bash
ssh -L 8000:localhost:8000 user@SERVER_IP
```

Then open `http://localhost:8000/dashboard/`. This tunnel is available only while the SSH session remains active.

## Repository layout

The repository root contains the complete Panel source required by the installer and updater, including `install.sh`, `update.sh`, Dockerfiles, `uv.lock`, `app/`, `dashboard/`, migrations, tests and supporting scripts. The separate IDONT NODE project is not bundled into this Panel repository.

## Support and contributions

- **Source code and releases:** [github.com/durwinam/IDONT-PANEL](https://github.com/durwinam/IDONT-PANEL)
- **Telegram community:** [t.me/idontProjectGP](https://t.me/idontProjectGP)

Please include the Panel version, relevant logs and a clear reproduction path when reporting a problem. Never post passwords, API tokens, private keys, `.env` files or unredacted backups.

---

<p align="center"><strong>Built with care by Durwinam · IDONT PROJECT</strong></p>

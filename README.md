<p align="center"><img src="docs/banner.svg" alt="IDONT PANEL" width="100%"></p>

<p align="center">
  <img src="dashboard/public/statics/favicon/idont-panel-logo.png" alt="IDONT PANEL logo" width="120">
</p>

<h1 align="center">🚀 IDONT PANEL</h1>
<p align="center"><strong>One panel for your users, nodes and every exit route</strong></p>
<p align="center">
  <a href="./README.md">🇬🇧 English</a> ·
  <a href="./README-fa.md">🇮🇷 فارسی</a> ·
  <a href="./README-zh-cn.md">🇨🇳 简体中文</a> ·
  <a href="./README-ru.md">🇷🇺 Русский</a>
</p>
<p align="center">
  <a href="https://github.com/durwinam/IDONT-PANEL"><img src="https://img.shields.io/badge/GitHub-IDONT--PANEL-181717?style=flat-square&logo=github" alt="GitHub"></a>
  <img src="https://img.shields.io/badge/Panel-0.8.0-2563eb?style=flat-square" alt="Panel 0.8.0">
  <img src="https://img.shields.io/badge/Node-0.4.0-059669?style=flat-square" alt="Node 0.4.0">
  <img src="https://img.shields.io/badge/License-see%20LICENSE-lightgrey?style=flat-square" alt="License">
  <a href="https://t.me/idontProjectGP"><img src="https://img.shields.io/badge/Telegram-Community-26A5E4?style=flat-square&logo=telegram" alt="Telegram"></a>
</p>

---

**IDONT PANEL** is a web control panel for proxy users, inbounds, nodes and subscriptions: Python backend, React dashboard, CLI and a dedicated installer in one repository. [IDONT NODE](https://github.com/durwinam/IDONT-NODE) is installed separately.

[Features](#-features) · [Install](#-installation) · [First owner](#-first-owner-account-temp-key) · [Update](#-update) · [Support](#-support)

## ✨ Features

### 🌍 One-click exits

| Exit | What you do | What happens |
|---|---|---|
| ☁️ **WARP** | Pick the inbounds | An account is registered and the keys are filled in |
| 🛡️ **NordVPN** | Paste an access token, pick a country | A NordLynx (WireGuard) outbound is built; the token is not stored |
| 📡 **Psiphon** | Pick the inbounds | Traffic goes to the Psiphon client on the node (Node 0.4.0) |

Find them under **Cores → Outbounds**. The outbound and its routing rule are created together; save the core to apply.

### ⚡ Live outbound ping
Press **Ping** on any outbound row, or **Test all**. The node measures it on the spot.

### 🖥️ Nodes and traffic
- Manage many nodes from one panel, with per-node WARP profiles.
- Inbound usage, upload/download statistics and billing multipliers.

### 👥 Users and admins
- Quotas, expiry dates, subscription links, QR codes and HWID tracking.
- Role-based access, group scoping, sub-operators and **My Hosts** per admin.
- Passkey login and API keys.

### ✈️ Telegram MTProto
Multiple clients, each with its own link/QR, status, quota and expiry.

### 🎨 Look and operations
The **VIP TEMPLATE** (Graphite & Coral) theme, four dashboard languages, backup tools, health checks, CLI and Docker Compose deployment.

> What is available depends on your nodes, settings and protocols.

## 📦 Installation

Run on a supported Linux server with internet access:

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```

The installer builds the Panel from this repository (it also uses pinned components from the PasarGuard scripts project). Defaults: app in `/opt/idontpanel`, data in `/var/lib/idontpanel`, port `8000`.

<details><summary><b>🗄️ Choose a database</b></summary>

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database sqlite
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mysql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mariadb
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database postgresql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```
</details>

<details><summary><b>🔒 SSL, ports and paths</b></summary>

```bash
# Configure SSL interactively
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl
# Certificate for a domain
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-domain panel.example.com
# Certificate for an IP
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-ip 203.0.113.10
# No SSL (testing or reverse proxy)
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --no-ssl
# Panel and subscription ports (must differ)
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --port 8000 --subscription-port 2096
# Custom locations
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb \
  --app-dir /opt/idontpanel --data-dir /var/lib/idontpanel
```
</details>

<details><summary><b>⚠️ Clean installation (destroys data)</b></summary>

Deletes the database, `.env` and Panel files, including users and certificates. Back up first. This is not an update.

```bash
sudo bash install.sh --local-source --clean-install --database timescaledb
```
</details>

## 🔑 First owner account (temp key)

**1.** On the server, create a key:

```bash
sudo idontpanel cli generate-temp-key
```

**2.** Copy the `Temp key` it prints. It works **once** and expires after **5 minutes**.

**3.** Open `https://YOUR_DOMAIN:8000/dashboard/`, choose the owner setup on the login page and paste the key.

**4.** Pick **Create**, enter a username and password, done.

The same kind of key also lets you **reset the owner password**, **make an existing admin the owner** or **delete the owner**. Never share it.

No domain yet? Tunnel over SSH and open `http://localhost:8000/dashboard/`:

```bash
ssh -L 8000:localhost:8000 user@SERVER_IP
```

## 🔄 Update

**1.** Back up the database, `.env`, encryption key and data folder.

**2.** Update the Panel:

```bash
sudo idontpanel update
```

**3.** Check it:

```bash
sudo idontpanel status
sudo idontpanel logs
sudo idontpanel restart
```

The updater uses the complete source from the `main` branch when available, otherwise the bundled source, with preflight checks and rollback protection.

**Node:** the Panel updater does not touch nodes. On each node server (replace `itp-node` with your instance name):

```bash
sudo update itp-node
```

**Psiphon on a node** (x86_64; you supply the Psiphon JSON config). From the node source folder:

```bash
sudo bash install.sh --psiphon-config /path/psiphon.json --psiphon-country DE
```

## 🗂️ Repository

`install.sh`, `update.sh`, Dockerfiles, `uv.lock`, `app/`, `dashboard/`, migrations, tests and scripts. IDONT NODE is not bundled.

## 💬 Support

- **Source and releases:** [github.com/durwinam/IDONT-PANEL](https://github.com/durwinam/IDONT-PANEL)
- **Telegram:** [t.me/idontProjectGP](https://t.me/idontProjectGP)

Include the version, relevant logs and steps to reproduce. Never post passwords, tokens, keys, `.env` files or backups.

---

<p align="center"><strong>Built with care by Durwinam · IDONT PROJECT</strong></p>

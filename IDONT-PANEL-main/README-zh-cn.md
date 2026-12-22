<p align="center"><img src="docs/banner.svg" alt="IDONT PANEL" width="100%"></p>

<p align="center">
  <img src="dashboard/public/statics/favicon/idont-panel-logo.png" alt="IDONT PANEL logo" width="120">
</p>

<h1 align="center">🚀 IDONT PANEL</h1>
<p align="center"><strong>一个面板，管理用户、节点和所有出口线路</strong></p>
<p align="center">
  <a href="./README.md">🇬🇧 English</a> ·
  <a href="./README-fa.md">🇮🇷 فارسی</a> ·
  <a href="./README-zh-cn.md">🇨🇳 简体中文</a> ·
  <a href="./README-ru.md">🇷🇺 Русский</a>
</p>
<p align="center">
  <a href="https://github.com/durwinam/IDONT-PANEL"><img src="https://img.shields.io/badge/GitHub-IDONT--PANEL-181717?style=flat-square&logo=github" alt="GitHub"></a>
  <img src="https://img.shields.io/badge/Panel-0.8.5-2563eb?style=flat-square" alt="Panel 0.8.5">
  <img src="https://img.shields.io/badge/Node-0.4.0-059669?style=flat-square" alt="Node 0.4.0">
  <img src="https://img.shields.io/badge/License-see%20LICENSE-lightgrey?style=flat-square" alt="License">
  <a href="https://t.me/idontProjectGP"><img src="https://img.shields.io/badge/Telegram-Community-26A5E4?style=flat-square&logo=telegram" alt="Telegram"></a>
</p>

---

**IDONT PANEL** 是用于管理代理用户、入站、节点和订阅的网页控制面板：Python 后端、React 仪表盘、CLI 和专用安装程序都在同一个仓库中。[IDONT NODE](https://github.com/durwinam/IDONT-NODE) 需单独安装。

[功能](#-功能) · [安装](#-安装) · [首个所有者](#-首个所有者账户临时密钥) · [更新](#-更新) · [支持](#-支持)

## ✨ 功能

### 🌍 一键出口

| 出口 | 你要做的 | 发生的事 |
|---|---|---|
| ☁️ **WARP** | 选择入站 | 自动注册账户并填入密钥 |
| 🛡️ **NordVPN** | 粘贴访问令牌，选择国家 | 生成 NordLynx（WireGuard）出站；令牌不会被保存 |
| 📡 **Psiphon** | 选择入站 | 流量转到节点上的 Psiphon 客户端（Node 0.4.0） |

位于 **Cores → Outbounds**。出站及其路由规则会一并创建；保存核心即可生效。

### ⚡ 出站实时 Ping
点击任意出站行的 **Ping**，或点击 **Test all**。节点会当场测量延迟。

### 🖥️ 节点与流量
- 在一个面板中管理多个节点，每个节点可使用独立的 WARP 配置。
- 入站用量、上传/下载统计和计费倍率。

### 👥 用户与管理员
- 流量配额、到期时间、订阅链接、二维码和 HWID 跟踪。
- 基于角色的权限、分组范围限制、子操作员，以及每位管理员的 **My Hosts**。
- Passkey 登录和 API 密钥。

### ✈️ Telegram MTProto
支持多个客户端，每个客户端有独立的链接/二维码、状态、配额和到期时间。

### 🎨 外观与运维
**VIP TEMPLATE**（Graphite & Coral）主题、四种仪表盘语言、备份工具、健康检查、CLI 以及 Docker Compose 部署。

> 可用功能取决于你的节点、设置和协议。

## 📦 安装

请在受支持且可联网的 Linux 服务器上运行。

安装程序会从本仓库构建面板（同时使用 PasarGuard 脚本项目中固定版本的组件）。默认值：应用位于 `/opt/idontpanel`，数据位于 `/var/lib/idontpanel`，端口 `8000`。

### 🗄️ 选择数据库安装（任选其一）

**TimescaleDB** ⭐ 推荐

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```

**PostgreSQL**

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database postgresql
```

**MySQL**

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mysql
```

**MariaDB**

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mariadb
```

**SQLite**

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database sqlite
```


<details><summary><b>🔒 SSL、端口和路径</b></summary>

```bash
# 交互式配置 SSL
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl
# 为域名申请证书
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-domain panel.example.com
# 为 IP 申请证书
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-ip 203.0.113.10
# 不使用 SSL（测试或反向代理）
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --no-ssl
# 面板和订阅端口（必须不同）
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --port 8000 --subscription-port 2096
# 自定义路径
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb \
  --app-dir /opt/idontpanel --data-dir /var/lib/idontpanel
```
</details>

<details><summary><b>⚠️ 全新安装（会删除数据）</b></summary>

会删除数据库、`.env` 和面板文件，包括用户和证书。请先备份。这不是更新。

```bash
sudo bash install.sh --local-source --clean-install --database timescaledb
```
</details>

## 🔑 首个所有者账户（临时密钥）

**1.** 在服务器上生成密钥：

```bash
sudo idontpanel cli generate-temp-key
```

**2.** 复制输出的 `Temp key`。它只能使用 **一次**，**5 分钟** 后过期。

**3.** 打开 `https://YOUR_DOMAIN:8000/dashboard/`，在登录页选择所有者设置并粘贴密钥。

**4.** 点击 **Create**，输入用户名和密码即可完成。

同类密钥还可用于 **重置所有者密码**、**将现有管理员设为所有者** 或 **删除所有者**。切勿泄露。

还没有域名？通过 SSH 隧道访问 `http://localhost:8000/dashboard/`：

```bash
ssh -L 8000:localhost:8000 user@SERVER_IP
```

## 🔄 更新

**1.** 备份数据库、`.env`、加密密钥和数据目录。

**2.** 更新面板：

```bash
sudo idontpanel update
```

**3.** 检查：

```bash
sudo idontpanel status
sudo idontpanel logs
sudo idontpanel restart
```

更新程序优先使用 `main` 分支的完整源码，不可用时使用自带源码，并带有预检和回滚保护。

**节点：** 面板更新程序不会改动节点。在每台节点服务器上执行（将 `itp-node` 替换为你的实例名）：

```bash
sudo update itp-node
```

**节点上的 Psiphon**（x86_64；需自行提供 Psiphon JSON 配置）。在节点源码目录中执行：

```bash
sudo bash install.sh --psiphon-config /path/psiphon.json --psiphon-country DE
```

## 🗂️ 仓库

`install.sh`、`update.sh`、Dockerfile、`uv.lock`、`app/`、`dashboard/`、迁移、测试和脚本。不包含 IDONT NODE。

## 💬 支持

- **源码与发布：** [github.com/durwinam/IDONT-PANEL](https://github.com/durwinam/IDONT-PANEL)
- **Telegram:** [t.me/idontProjectGP](https://t.me/idontProjectGP)

请附上版本号、相关日志和复现步骤。切勿发布密码、令牌、密钥、`.env` 文件或备份。

---

<p align="center"><strong>由 Durwinam 用心打造 · IDONT PROJECT</strong></p>

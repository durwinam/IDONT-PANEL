<p align="center">
  <a href="https://github.com/PasarGuard/panel" target="_blank" rel="noopener noreferrer">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://github.com/PasarGuard/PasarGuard.github.io/raw/main/public/logos/PasarGuard-white-logo.png">
      <img width="160" height="160" src="https://github.com/PasarGuard/PasarGuard.github.io/raw/main/public/logos/PasarGuard-black-logo.png">
    </picture>
  </a>
</p>

<h1 align="center">🛡️ PasarGuard</h1>

<p align="center">
    <strong>统一且抗审查的代理管理解决方案</strong>
</p>

---

<br/>
<p align="center">
    <a href="#">
        <img src="https://img.shields.io/github/actions/workflow/status/PasarGuard/panel/build.yml?style=flat-square" />
    </a>
    <a href="https://hub.docker.com/r/PasarGuard/panel" target="_blank">
        <img src="https://img.shields.io/docker/pulls/PasarGuard/panel?style=flat-square&logo=docker" />
    </a>
    <a href="#">
        <img src="https://img.shields.io/github/license/PasarGuard/panel?style=flat-square" />
    </a>
    <a href="https://t.me/Pasar_Guard" target="_blank">
        <img src="https://img.shields.io/badge/telegram-group-blue?style=flat-square&logo=telegram" />
    </a>
    <a href="#">
        <img src="https://img.shields.io/badge/twitter-commiunity-blue?style=flat-square&logo=twitter" />
    </a>
    <a href="#">
        <img src="https://img.shields.io/github/stars/PasarGuard/panel?style=social" />
    </a>
</p>

<p align="center">
 <a href="./README.md">
 🇺🇸 English
 </a>
 /
 <a href="./README-fa.md">
 🇮🇷 فارسی
 </a>
  /
  <a href="./README-zh-cn.md">
 🇨🇳 简体中文
 </a>
   /
  <a href="./README-ru.md">
 🇷🇺 Русский
 </a>
</p>

<p align="center">
  <a href="https://github.com/PasarGuard/panel" target="_blank" rel="noopener noreferrer" >
    <img src="https://github.com/PasarGuard/PasarGuard.github.io/raw/main/public/logos/screenshot.png" alt="PasarGuard 截图" width="600" height="auto">
  </a>
</p>

## 📋 目录

> **快速导航** - 跳转到下面的任何部分

-   [📖 概述](#-概述)
    -   [🤔 为什么要使用 PasarGuard？](#-为什么要使用-pasarguard)
        -   [✨ 功能](#-功能)
-   [🚀 安装指南](#-安装指南)
-   [📚 文档](#-文档)
-   [💖 捐赠](#-捐赠)

---

# 📖 概述

> **什么是 PasarGuard？**

PasarGuard 是一个强大的代理管理工具，为处理数百个代理账户提供直观高效的界面。使用 Python 和 React.js 构建，它结合了性能、可扩展性和易用性，简化大规模代理管理。它同时支持 [Xray-core](https://github.com/XTLS/Xray-core) 与 [WireGuard](https://www.wireguard.com/)，以实现最大性能。

---

## 🤔 为什么要使用 PasarGuard？

> **简单、强大、可靠**

PasarGuard 是一个用户友好、功能丰富且可靠的代理管理工具。它允许您为用户创建和管理多个代理，无需复杂配置。通过其内置的 Web 界面，您可以轻松监控活动、修改设置和控制用户访问限制——所有这些都来自一个便捷的仪表板。

---

### ✨ 功能

<div align="left">

**🌐 Web 界面和 API**
- 内置 **Web UI** 仪表板
- 完全功能的 **REST API** 后端
- **多节点** 支持用于基础设施分发

**🔐 协议和安全**
- 支持 **Vmess**、**VLESS**、**Trojan**、**Shadowsocks**、**WireGuard** 与 **Hysteria2**
- **TLS** 和 **REALITY** 支持
- 单个用户的 **多协议**

**👥 用户管理**
- 单个 inbound 上的 **多用户**
- **单个端口** 上的 **多 inbound**（支持 fallbacks）
- **流量** 和 **过期日期** 限制
- **周期性** 流量限制（每日、每周等）
- **HWID/设备限制**，用于基于硬件的访问控制

**🔗 订阅和分享**
- 与 **V2ray**、**Clash** 和 **ClashMeta** 兼容的 **订阅链接**
- 自动 **分享链接** 和 **二维码** 生成器
- 系统监控和 **流量统计**

**🛠️ 工具和自定义**
- 可自定义的 xray 配置
- 集成的 **Telegram Bot**
- **命令行界面 (CLI)**
- **多语言** 支持
- 支持带 **RBAC** 的 **多管理员**，可配置细粒度权限和访问范围

</div>

---

# 🚀 安装指南

PasarGuardPro 使用与官方 PasarGuard 相同的安装流程。`install.sh` 会获取固定版本的官方安装脚本及其共享库，并保留原版的交互提示、依赖检查、SSL 向导、Docker Compose 数据库部署和可选 Node 安装步骤。Pro 适配层只调整产品名称、专用目录、本地 Pro 镜像构建、加密密钥和数据隔离。

```bash
sudo bash install.sh
```

SQLite 是官方默认数据库。也可以通过官方参数选择其他数据库：

```bash
sudo bash install.sh --database mysql
sudo bash install.sh --database mariadb
sudo bash install.sh --database postgresql
sudo bash install.sh --database timescaledb
```

SSL 向导支持 `--ssl`、`--no-ssl`、`--ssl-domain panel.example.com` 和 `--ssl-http-port PORT`。Panel 镜像从本 ZIP 中的 `Dockerfile` 和 Dashboard lockfile 本地构建。主机数据目录为 `/var/lib/pasarguardpro`，容器内仍使用 `/var/lib/pasarguard`，以保持应用兼容性。

管理命令：

```bash
sudo pasarguardpro status
sudo pasarguardpro logs
sudo pasarguardpro restart
sudo pasarguardpro cli generate-temp-key
```

已有 Pro 安装或旧版 Release 布局会转入数据保护升级流程，而不会被当作全新安装覆盖。原版 `/usr/local/bin/pasarguard` 命令不会被替换。

### 📋 安装后：

**配置文件：** `/opt/pasarguardpro/.env`  
**数据文件：** `/var/lib/pasarguardpro`  
**面板地址：** `https://YOUR_DOMAIN:8000/dashboard/`

---

```bash
ssh -L 8000:localhost:8000 user@serverip
```

然后访问：`http://localhost:8000/dashboard/`

> ⚠️ **仅用于测试** - 关闭 SSH 终端时您将失去访问权限。

### 🔧 下一步：

```bash
# 生成用于设置 owner 账户的一次性临时密钥
pasarguard cli generate-temp-key

# 在仪表板登录页使用该密钥创建 owner 账户

# 获取帮助
pasarguard --help
```

---

# 📚 文档

<div align="left">

**📖 官方文档** - 完整指南可在以下位置获得：

🇺🇸 **[English](https://PasarGuard.github.io/PasarGuard)**

🇮🇷 **[فارسی](https://PasarGuard.github.io/PasarGuard)**

🇷🇺 **[Русский](https://PasarGuard.github.io/PasarGuard)**

</div>

> **贡献：** 在 [GitHub](https://github.com/PasarGuard/PasarGuard.github.io) 上帮助改进文档

---

# 💖 捐赠

<div align="left">

> **支持 PasarGuard 开发**

如果 PasarGuard 对您有帮助，请考虑支持其开发：

[![Donate](https://img.shields.io/badge/Donate-Support%20Us-green?style=for-the-badge)](http://donate.pasarguard.org)

**感谢您的支持！** 💖

</div>

---

<p align="center">
  Made with ❤️ for Internet freedom
</p>

<p align="center">
  <img src="dashboard/public/statics/favicon/idont-panel-logo.png" alt="IDONT PANEL 标志" width="148">
</p>

<h1 align="center">🚀 IDONT PANEL</h1>
<p align="center"><strong>专业的代理基础设施、用户与节点管理面板</strong></p>
<p align="center">
  <a href="./README.md">🇬🇧 English</a> ·
  <a href="./README-fa.md">🇮🇷 فارسی</a> ·
  <a href="./README-zh-cn.md">🇨🇳 简体中文</a> ·
  <a href="./README-ru.md">🇷🇺 Русский</a>
</p>

---

## 📖 项目简介

**IDONT PANEL** 是一个用于管理代理用户、Inbound、节点和订阅分发的 Web 控制面板。项目包含 Python 后端、React 仪表板、数据库迁移、命令行工具和专用安装程序。**IDONT NODE** 项目单独发布和安装。

## ✨ 主要功能

- **多节点管理（Multi-Node）：** 在统一面板中管理已连接节点及其资源。
- **Inbound 与流量统计：** 查看每个 Inbound 的使用情况，统计上传/下载流量，并支持可配置的计费倍率。
- **用户和订阅管理：** 管理用户、流量配额、到期时间、订阅链接和二维码。
- **多管理员与 RBAC：** 配置角色、权限以及每位管理员可访问的用户组范围。
- **My Hosts：** Owner 可以为管理员分配专属主机，并针对每位管理员单独启用或禁用 My Hosts 功能。
- **Telegram MTProto：** 管理多个 MTProto 客户端，支持独立链接和二维码、启用/禁用、流量配额、到期时间及流量统计。
- **WARP 配置管理：** 通过 Panel/Node 集成管理已配置的 WARP 配置文件。
- **VIP TEMPLATE：** Graphite & Coral 主题，以及其他可用外观选项。
- **运维工具：** CLI、健康检查、Docker Compose 部署，以及带备份保护的安装和更新流程。
- **多语言界面：** 仪表板支持波斯语、英语、俄语和中文。

实际可用功能取决于已连接的节点、启用的设置和配置的协议。

## 🚀 从 GitHub 安装

以下命令会从我们自己的仓库 `durwinam/IDONT-PANEL` 下载 **Panel 源代码**，安装程序会使用该源码构建面板。

> 技术说明：安装流程的通用部分仍使用 PasarGuard scripts 项目中固定版本的辅助安装脚本和 Docker Compose 模板。这些仅为安装器依赖；Panel 本身的源代码来自 IDONT PANEL 仓库。

### 下载 main 分支最新源码

在 Linux 服务器上执行：

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```

安装程序会检查源码和依赖、配置所选数据库，并通过 Docker Compose 部署 Panel。

默认路径：
- 应用目录：`/opt/idontpanel`
- 持久化数据：`/var/lib/idontpanel`
- Panel 默认端口：`8000`

### 选择数据库

下载并解压源码后，在项目目录中选择并运行其中一条命令：

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database sqlite
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mysql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mariadb
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database postgresql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```

对于存储时间序列流量统计的部署，可以选择 **TimescaleDB**。轻量级部署也可以选择 SQLite。

### SSL、端口和安装路径

```bash
# 交互式 SSL 配置
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl

# 为域名申请证书
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-domain panel.example.com

# 为 IP 地址申请证书
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-ip 203.0.113.10

# 关闭 SSL（用于受控测试或反向代理环境）
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --no-ssl

# 设置 Panel 端口和额外的订阅 TCP 端口
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --port 8000 --subscription-port 2096

# 自定义应用和数据目录
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
  --app-dir /opt/idontpanel --data-dir /var/lib/idontpanel
```

请将示例域名和 IP 替换为服务器的实际值。额外订阅端口必须与 Panel 主端口不同。

### ⚠️ 全新安装 — 会删除现有数据

`--clean-install` 仅用于明确执行全新部署。确认后，安装程序会删除现有 Panel 安装数据，包括 `.env`、数据库和持久化面板文件。这可能永久删除用户、设置以及保存在 Panel 数据目录中的证书。

运行前，请创建并验证数据库、`.env`、加密密钥和持久化数据的备份。

```bash
sudo bash install.sh --local-source --clean-install --database timescaledb
```

不要将此命令用于常规更新。

## 🔄 更新现有面板

安装后使用管理命令：

```bash
sudo idontpanel status
sudo idontpanel update
sudo idontpanel logs
sudo idontpanel restart
sudo idontpanel cli generate-temp-key
```

更新器会检查仓库 `main` 分支是否包含完整源码；可用时使用该源码，否则可以回退到当前安装包中的源码。更新流程包含预检查和失败回滚保护。

更新前，请确保数据库、`.env`、加密密钥和持久化数据均有可恢复的备份。**IDONT NODE** 服务独立管理，不会随 Panel 更新。

## 👑 创建 Owner 账户

```bash
sudo idontpanel cli generate-temp-key
```

打开 Dashboard 登录页面，输入一次性密钥并按照流程创建 Owner 账户。请勿公开该密钥。

## 🌐 访问 Dashboard

配置域名和 SSL 后访问：

```text
https://YOUR_DOMAIN:8000/dashboard/
```

临时 SSH 端口转发：

```bash
ssh -L 8000:localhost:8000 user@SERVER_IP
```

然后打开 `http://localhost:8000/dashboard/`。关闭 SSH 会话后，该隧道也会断开。

## 📁 仓库结构

仓库根目录包含完整 Panel 源码，包括 `install.sh`、`update.sh`、Dockerfile、`uv.lock`、`app/`、`dashboard/`、数据库迁移、测试和辅助脚本。**IDONT NODE** 源码保存在独立仓库中。

## 💬 支持与贡献

- **源代码与发布：** [github.com/durwinam/IDONT-PANEL](https://github.com/durwinam/IDONT-PANEL)
- **Telegram 社区：** [t.me/idontProjectGP](https://t.me/idontProjectGP)

提交问题时请提供 Panel 版本、相关日志和复现步骤。不要公开密码、API Token、私钥、`.env` 文件或未脱敏的备份。

---

<p align="center"><strong>由 Durwinam 精心构建 · IDONT PROJECT</strong></p>

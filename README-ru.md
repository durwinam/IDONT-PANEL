<p align="center"><img src="docs/banner.svg" alt="IDONT PANEL" width="100%"></p>

<p align="center">
  <img src="dashboard/public/statics/favicon/idont-panel-logo.png" alt="IDONT PANEL logo" width="120">
</p>

<h1 align="center">🚀 IDONT PANEL</h1>
<p align="center"><strong>Одна панель для пользователей, нод и всех маршрутов выхода</strong></p>
<p align="center">
  <a href="./README.md">🇬🇧 English</a> ·
  <a href="./README-fa.md">🇮🇷 فارسی</a> ·
  <a href="./README-zh-cn.md">🇨🇳 简体中文</a> ·
  <a href="./README-ru.md">🇷🇺 Русский</a>
</p>
<p align="center">
  <a href="https://github.com/durwinam/IDONT-PANEL"><img src="https://img.shields.io/badge/GitHub-IDONT--PANEL-181717?style=flat-square&logo=github" alt="GitHub"></a>
  <img src="https://img.shields.io/badge/Panel-0.8.2-2563eb?style=flat-square" alt="Panel 0.8.2">
  <img src="https://img.shields.io/badge/Node-0.4.0-059669?style=flat-square" alt="Node 0.4.0">
  <img src="https://img.shields.io/badge/License-see%20LICENSE-lightgrey?style=flat-square" alt="License">
  <a href="https://t.me/idontProjectGP"><img src="https://img.shields.io/badge/Telegram-Community-26A5E4?style=flat-square&logo=telegram" alt="Telegram"></a>
</p>

---

**IDONT PANEL** — веб-панель управления прокси-пользователями, инбаундами, нодами и подписками: бэкенд на Python, дашборд на React, CLI и собственный установщик в одном репозитории. [IDONT NODE](https://github.com/durwinam/IDONT-NODE) устанавливается отдельно.

[Возможности](#-возможности) · [Установка](#-установка) · [Первый владелец](#-первая-учётная-запись-владельца-временный-ключ) · [Обновление](#-обновление) · [Поддержка](#-поддержка)

## ✨ Возможности

### 🌍 Выходы в один клик

| Выход | Что делаете вы | Что происходит |
|---|---|---|
| ☁️ **WARP** | Выберите инбаунды | Аккаунт регистрируется, ключи заполняются автоматически |
| 🛡️ **NordVPN** | Вставьте токен доступа, выберите страну | Создаётся аутбаунд NordLynx (WireGuard); токен не сохраняется |
| 📡 **Psiphon** | Выберите инбаунды | Трафик идёт в клиент Psiphon на ноде (Node 0.4.0) |

Находятся в разделе **Cores → Outbounds**. Аутбаунд и его правило маршрутизации создаются вместе; сохраните ядро, чтобы применить изменения.

### ⚡ Живой пинг аутбаундов
Нажмите **Ping** в строке любого аутбаунда или **Test all**. Нода измеряет задержку на месте.

### 🖥️ Ноды и трафик
- Управление множеством нод из одной панели, с отдельными профилями WARP для каждой ноды.
- Использование инбаундов, статистика загрузки/отдачи и множители тарификации.

### 👥 Пользователи и администраторы
- Квоты, сроки действия, ссылки подписки, QR-коды и учёт HWID.
- Ролевой доступ, ограничение по группам, суб-операторы и **My Hosts** для каждого администратора.
- Вход по passkey и API-ключи.

### ✈️ Telegram MTProto
Несколько клиентов, у каждого своя ссылка/QR, статус, квота и срок действия.

### 🎨 Внешний вид и эксплуатация
Тема **VIP TEMPLATE** (Graphite & Coral), четыре языка дашборда, инструменты резервного копирования, проверки состояния, CLI и развёртывание через Docker Compose.

> Доступные функции зависят от ваших нод, настроек и протоколов.

## 📦 Установка

Запускайте на поддерживаемом Linux-сервере с доступом в интернет.

Установщик собирает панель из этого репозитория (также используются зафиксированные компоненты из проекта скриптов PasarGuard). По умолчанию: приложение в `/opt/idontpanel`, данные в `/var/lib/idontpanel`, порт `8000`.

### 🗄️ Установка с вашей базой данных (выберите одну)

**TimescaleDB** ⭐ Рекомендуется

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


<details><summary><b>🔒 SSL, порты и пути</b></summary>

```bash
# Интерактивная настройка SSL
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl
# Сертификат для домена
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-domain panel.example.com
# Сертификат для IP
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-ip 203.0.113.10
# Без SSL (тест или reverse proxy)
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --no-ssl
# Порты панели и подписки (должны различаться)
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --port 8000 --subscription-port 2096
# Свои пути
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb \
  --app-dir /opt/idontpanel --data-dir /var/lib/idontpanel
```
</details>

<details><summary><b>⚠️ Чистая установка (удаляет данные)</b></summary>

Удаляет базу данных, `.env` и файлы панели, включая пользователей и сертификаты. Сначала сделайте резервную копию. Это не обновление.

```bash
sudo bash install.sh --local-source --clean-install --database timescaledb
```
</details>

## 🔑 Первая учётная запись владельца (временный ключ)

**1.** На сервере создайте ключ:

```bash
sudo idontpanel cli generate-temp-key
```

**2.** Скопируйте выведенный `Temp key`. Он работает **один раз** и истекает через **5 минут**.

**3.** Откройте `https://YOUR_DOMAIN:8000/dashboard/`, на странице входа выберите настройку владельца и вставьте ключ.

**4.** Нажмите **Create**, введите имя пользователя и пароль — готово.

Такой же ключ позволяет **сбросить пароль владельца**, **назначить существующего администратора владельцем** или **удалить владельца**. Никому его не передавайте.

Нет домена? Пробросьте туннель по SSH и откройте `http://localhost:8000/dashboard/`:

```bash
ssh -L 8000:localhost:8000 user@SERVER_IP
```

## 🔄 Обновление

**1.** Сделайте резервную копию базы данных, `.env`, ключа шифрования и папки данных.

**2.** Обновите панель:

```bash
sudo idontpanel update
```

**3.** Проверьте:

```bash
sudo idontpanel status
sudo idontpanel logs
sudo idontpanel restart
```

Обновлятор использует полный исходный код из ветки `main`, если он доступен, иначе — встроенный исходный код; выполняются предварительные проверки и предусмотрен откат.

**Нода:** обновлятор панели не затрагивает ноды. На каждом сервере ноды (замените `itp-node` на имя вашего экземпляра):

```bash
sudo update itp-node
```

**Psiphon на ноде** (x86_64; JSON-конфиг Psiphon предоставляете вы). Из папки исходного кода ноды:

```bash
sudo bash install.sh --psiphon-config /path/psiphon.json --psiphon-country DE
```

## 🗂️ Репозиторий

`install.sh`, `update.sh`, Dockerfile, `uv.lock`, `app/`, `dashboard/`, миграции, тесты и скрипты. IDONT NODE не входит в состав.

## 💬 Поддержка

- **Исходный код и релизы:** [github.com/durwinam/IDONT-PANEL](https://github.com/durwinam/IDONT-PANEL)
- **Telegram:** [t.me/idontProjectGP](https://t.me/idontProjectGP)

Укажите версию, соответствующие логи и шаги воспроизведения. Никогда не публикуйте пароли, токены, ключи, файлы `.env` и резервные копии.

---

<p align="center"><strong>Сделано с заботой — Durwinam · IDONT PROJECT</strong></p>

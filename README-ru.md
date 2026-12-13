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
    <strong>Унифицированное решение для управления прокси, устойчивое к цензуре</strong>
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
    <img src="https://github.com/PasarGuard/PasarGuard.github.io/raw/main/public/logos/screenshot.png" alt="PasarGuard скриншоты" width="600" height="auto">
  </a>
</p>

## 📋 Содержание

> **Быстрая навигация** - Перейдите к любому разделу ниже

-   [📖 Обзор](#-обзор)
    -   [🤔 Зачем использовать PasarGuard?](#-зачем-использовать-pasarguard)
        -   [✨ Функции](#-функции)
-   [🚀 Руководство по установке](#-руководство-по-установке)
-   [📚 Документация](#-документация)
-   [💖 Пожертвования](#-пожертвования)

---

# 📖 Обзор

> **Что такое PasarGuard?**

PasarGuard — это мощный инструмент управления прокси-серверами, который предлагает интуитивно понятный и эффективный интерфейс для работы с сотнями прокси-аккаунтов. Построенный на Python и React.js, он сочетает производительность, масштабируемость и простоту использования для упрощения управления прокси в больших масштабах. Он поддерживает и [Xray-core](https://github.com/XTLS/Xray-core), и [WireGuard](https://www.wireguard.com/) для максимальной производительности.

---

## 🤔 Зачем использовать PasarGuard?

> **Простой, Мощный, Надежный**

PasarGuard — это удобный, многофункциональный и надежный инструмент управления прокси-серверами. Он позволяет создавать и управлять несколькими прокси для ваших пользователей без необходимости сложной настройки. С помощью встроенного веб-интерфейса вы можете легко отслеживать активность, изменять настройки и контролировать ограничения доступа пользователей — все из одного удобного панели управления.

---

### ✨ Функции

<div align="left">

**🌐 Веб-интерфейс и API**
- Встроенная панель управления **Web UI**
- Полностью функциональный бэкенд **REST API**
- Поддержка **Multi-Node** для распределения инфраструктуры

**🔐 Протоколы и безопасность**
- Поддержка **Vmess**, **VLESS**, **Trojan**, **Shadowsocks**, **WireGuard** и **Hysteria2**
- Поддержка **TLS** и **REALITY**
- **Мультипротокол** для одного пользователя

**👥 Управление пользователями**
- **Мультипользователь** на одном inbound
- **Мультиinbound** на **одном порту** (поддержка fallbacks)
- Ограничения по **трафику** и **сроку действия**
- **Периодические** ограничения трафика (ежедневно, еженедельно и т.д.)
- Ограничения **HWID/устройств** для контроля доступа по оборудованию

**🔗 Подписки и обмен**
- **Ссылка подписки** совместимая с **V2ray**, **Clash** и **ClashMeta**
- Автоматический генератор **ссылок для обмена** и **QR-кодов**
- Мониторинг системы и **статистика трафика**

**🛠️ Инструменты и настройка**
- Настраиваемая конфигурация xray
- Встроенный **Telegram Bot**
- **Интерфейс командной строки (CLI)**
- Поддержка **многоязычности**
- Поддержка **множественных администраторов** с **RBAC** для детальных прав и ограниченных областей доступа

</div>

---

# 🚀 Руководство по установке

PasarGuardPro использует тот же установочный процесс, что и официальный PasarGuard. `install.sh` загружает закреплённую версию официального установщика и его библиотек, сохраняя исходные интерактивные вопросы, проверки зависимостей, мастер SSL, развёртывание Docker Compose и необязательный шаг установки Node. Адаптер Pro меняет только имя продукта, отдельные каталоги, локальную сборку Pro-образа, ключ шифрования и изоляцию данных.

```bash
sudo bash install.sh
```

SQLite остаётся базой данных по умолчанию. Другие базы выбираются официальным параметром:

```bash
sudo bash install.sh --database mysql
sudo bash install.sh --database mariadb
sudo bash install.sh --database postgresql
sudo bash install.sh --database timescaledb
```

Мастер SSL поддерживает `--ssl`, `--no-ssl`, `--ssl-domain panel.example.com` и `--ssl-http-port PORT`. Образ Panel собирается локально из `Dockerfile` и lockfile Dashboard в этом ZIP. Каталог данных хоста — `/var/lib/pasarguardpro`; внутри контейнера сохраняется путь `/var/lib/pasarguard` для совместимости приложения.

Команды управления:

```bash
sudo pasarguardpro status
sudo pasarguardpro logs
sudo pasarguardpro restart
sudo pasarguardpro cli generate-temp-key
```

Существующие установки Pro и старые Release-based структуры переводятся в безопасный режим обновления/миграции, а не перезаписываются как новая установка. Команда оригинального `/usr/local/bin/pasarguard` остаётся нетронутой.

### 📋 После установки:

**Конфигурация:** `/opt/pasarguardpro/.env`  
**Данные:** `/var/lib/pasarguardpro`  
**Панель:** `https://YOUR_DOMAIN:8000/dashboard/`

---

```bash
ssh -L 8000:localhost:8000 user@serverip
```

Затем доступ: `http://localhost:8000/dashboard/`

> ⚠️ **Только для тестирования** - Вы потеряете доступ при закрытии SSH-терминала.

### 🔧 Следующие шаги:

```bash
# Сгенерировать одноразовый временный ключ для настройки owner-аккаунта
pasarguard cli generate-temp-key

# Используйте ключ на странице входа в панель, чтобы создать owner-аккаунт

# Получить справку
pasarguard --help
```

---

# 📚 Документация

<div align="left">

**📖 Официальная документация** - Полные руководства доступны на:

🇺🇸 **[English](https://PasarGuard.github.io/PasarGuard)**

🇮🇷 **[فارسی](https://PasarGuard.github.io/PasarGuard)**

🇷🇺 **[Русский](https://PasarGuard.github.io/PasarGuard)**

</div>

> **Участие:** Помогите улучшить документацию на [GitHub](https://github.com/PasarGuard/PasarGuard.github.io)

---

# 💖 Пожертвования

<div align="left">

> **Поддержка разработки PasarGuard**

Если PasarGuard помогает вам, рассмотрите возможность поддержки его разработки:

[![Donate](https://img.shields.io/badge/Donate-Support%20Us-green?style=for-the-badge)](http://donate.pasarguard.org)

**Спасибо за вашу поддержку!** 💖

</div>

---

<p align="center">
  Made with ❤️ for Internet freedom
</p>

<p align="center">
  <img src="dashboard/public/statics/favicon/idont-panel-logo.png" alt="Логотип IDONT PANEL" width="148">
</p>

<h1 align="center">🚀 IDONT PANEL</h1>
<p align="center"><strong>Профессиональное управление прокси-инфраструктурой, пользователями и узлами</strong></p>
<p align="center">
  <a href="./README.md">🇬🇧 English</a> ·
  <a href="./README-fa.md">🇮🇷 فارسی</a> ·
  <a href="./README-zh-cn.md">🇨🇳 简体中文</a> ·
  <a href="./README-ru.md">🇷🇺 Русский</a>
</p>

---

## 📖 Обзор

**IDONT PANEL** — веб-панель для управления прокси-пользователями, inbound, узлами и выдачей подписок. Проект объединяет backend на Python, React Dashboard, миграции базы данных, CLI и собственный установщик. Проект **IDONT NODE** распространяется и устанавливается отдельно.

## ✨ Основные возможности

- **Multi-Node:** управление подключёнными узлами и их ресурсами из единой панели.
- **Статистика inbound и трафика:** просмотр использования каждого inbound, учёт Upload/Download и настраиваемые коэффициенты тарификации.
- **Пользователи и подписки:** управление пользователями, квотами, сроками действия, ссылками подписок и QR-кодами.
- **Несколько администраторов и RBAC:** роли, права доступа и ограничение доступных групп для каждого администратора.
- **My Hosts:** владелец может назначать персональные хосты администраторам и отдельно включать или отключать функцию My Hosts для каждого администратора.
- **Telegram MTProto:** управление несколькими MTProto-клиентами с отдельными ссылками и QR-кодами, включением/отключением, квотами, сроком действия и статистикой трафика.
- **WARP:** управление настроенными профилями WARP через интеграцию Panel/Node.
- **VIP TEMPLATE:** тема Graphite & Coral и другие доступные варианты оформления.
- **Инструменты эксплуатации:** CLI, проверки работоспособности, Docker Compose, а также процессы установки и обновления с защитой резервного копирования.
- **Локализация:** интерфейс на персидском, английском, русском и китайском языках.

Набор доступных функций зависит от подключённых узлов, включённых настроек и настроенных протоколов.

## 🚀 Установка из GitHub

Команды ниже загружают **исходный код Panel из нашего репозитория** `durwinam/IDONT-PANEL`; установщик собирает Panel из этого исходного кода.

> Техническое примечание: для общих этапов установки используются закреплённые версии вспомогательных скриптов и шаблонов Docker Compose из проекта PasarGuard. Это вспомогательные зависимости установщика; исходный код Panel берётся из репозитория IDONT PANEL.

### Загрузка последней версии ветки main

Выполните на Linux-сервере:

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```

Установщик проверяет исходный код и зависимости, настраивает выбранную базу данных и разворачивает Panel с помощью Docker Compose.

Пути по умолчанию:
- Приложение: `/opt/idontpanel`
- Постоянные данные: `/var/lib/idontpanel`
- Порт Panel по умолчанию: `8000`

### Выбор базы данных

После загрузки и распаковки исходного кода выполните одну из команд в каталоге проекта:

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database sqlite
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mysql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mariadb
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database postgresql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```

Для развёртываний, где хранятся временные ряды статистики трафика, можно выбрать **TimescaleDB**. SQLite также доступна для лёгких установок.

### SSL, порты и пути

```bash
# Интерактивная настройка SSL
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl

# Сертификат для домена
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-domain panel.example.com

# Сертификат для IP
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-ip 203.0.113.10

# Отключить SSL для контролируемого тестирования или Reverse Proxy
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --no-ssl

# Основной порт панели и дополнительный TCP-порт подписок
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --port 8000 --subscription-port 2096

# Переопределить каталоги приложения и данных
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
  --app-dir /opt/idontpanel --data-dir /var/lib/idontpanel
```

Замените примеры домена и IP реальными значениями. Дополнительный порт подписок должен отличаться от основного порта панели.

### ⚠️ Чистая установка — удаление данных

Параметр `--clean-install` предназначен только для полного развёртывания с нуля. После подтверждения установщик удаляет существующие данные Panel, включая `.env`, базу данных и постоянные файлы панели. Это может безвозвратно удалить пользователей, настройки и сертификаты, хранящиеся в каталоге данных.

Перед запуском создайте и проверьте резервные копии базы данных, `.env`, ключа шифрования и постоянных данных.

```bash
sudo bash install.sh --local-source --clean-install --database timescaledb
```

Не используйте эту команду для обычного обновления.

## 🔄 Обновление

После установки используйте команду управления:

```bash
sudo idontpanel status
sudo idontpanel update
sudo idontpanel logs
sudo idontpanel restart
sudo idontpanel cli generate-temp-key
```

Обновлятор проверяет ветку `main` на наличие полного исходного кода и использует её, если она доступна; в противном случае может применяться исходный код текущего пакета. Предусмотрены предварительные проверки и механизмы отката при ошибке.

Перед обновлением сделайте проверенную резервную копию базы данных, `.env`, ключа шифрования и постоянных данных. Сервисы **IDONT NODE** управляются отдельно и не обновляются вместе с Panel.

## 👑 Создание учётной записи Owner

```bash
sudo idontpanel cli generate-temp-key
```

Откройте страницу входа в Dashboard, введите одноразовый ключ и завершите создание учётной записи Owner. Не публикуйте этот ключ.

## 🌐 Доступ к Dashboard

После настройки домена и SSL:

```text
https://YOUR_DOMAIN:8000/dashboard/
```

Для временного доступа через SSH:

```bash
ssh -L 8000:localhost:8000 user@SERVER_IP
```

Затем откройте `http://localhost:8000/dashboard/`. Туннель работает только пока открыта SSH-сессия.

## 📁 Структура репозитория

В корне репозитория находится полный исходный код Panel: `install.sh`, `update.sh`, Dockerfile, `uv.lock`, каталоги `app/` и `dashboard/`, миграции, тесты и вспомогательные скрипты. Исходный код **IDONT NODE** хранится отдельно.

## 💬 Поддержка

- **Репозиторий:** [github.com/durwinam/IDONT-PANEL](https://github.com/durwinam/IDONT-PANEL)
- **Telegram:** [t.me/idontProjectGP](https://t.me/idontProjectGP)

При сообщении об ошибке укажите версию Panel, соответствующие журналы и шаги воспроизведения. Не публикуйте пароли, API-токены, приватные ключи, `.env` или резервные копии без удаления секретов.

---

<p align="center"><strong>Разработано Durwinam · IDONT PROJECT</strong></p>

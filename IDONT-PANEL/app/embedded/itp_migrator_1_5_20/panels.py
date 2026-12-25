"""Panel definitions and migration capability matrix."""

from app.models import PanelInfo, PanelPrerequisites

# IDONT-PANEL supported install engines (the wizard links to the official installer)
PASARGUARD_INSTALL_DBS = ["timescaledb", "postgresql", "mysql", "mariadb", "sqlite"]

SCRIPT_URL = ""
DOCS_INSTALL_URL = "https://github.com/durwinam/IDONT-PANEL#readme"
DOCS_NODE_URL = ""
PANEL_GITHUB_URL = "https://github.com/durwinam/IDONT-PANEL"

# Official IDONT-PANEL installer commands (run on the server as root)
PASARGUARD_INSTALL_COMMANDS: dict[str, dict] = {
    "timescaledb": {
        "label": {"en": "TimescaleDB", "fa": "TimescaleDB (پیشنهادی)", "ru": "TimescaleDB"},
        "desc": {"en": "Install IDONT-PANEL from its release package and select TimescaleDB during setup.", "fa": "بسته انتشار IDONT-PANEL را نصب کنید و هنگام نصب TimescaleDB (پیشنهادی) را انتخاب کنید.", "ru": "Install IDONT-PANEL and select TimescaleDB."},
        "cmd": 'TMP_DIR="$(mktemp -d)" && curl -fsSL https://codeload.github.com/durwinam/IDONT-PANEL/tar.gz/refs/heads/main | tar -xz -C "$TMP_DIR" && sudo bash "$TMP_DIR/IDONT-PANEL-main/install.sh" --database timescaledb && rm -rf "$TMP_DIR"',
    },
    "postgresql": {
        "label": {"en": "PostgreSQL", "fa": "PostgreSQL", "ru": "PostgreSQL"},
        "desc": {"en": "Install IDONT-PANEL from its release package and select PostgreSQL during setup.", "fa": "بسته انتشار IDONT-PANEL را نصب کنید و هنگام نصب PostgreSQL را انتخاب کنید.", "ru": "Install IDONT-PANEL and select PostgreSQL."},
        "cmd": 'TMP_DIR="$(mktemp -d)" && curl -fsSL https://codeload.github.com/durwinam/IDONT-PANEL/tar.gz/refs/heads/main | tar -xz -C "$TMP_DIR" && sudo bash "$TMP_DIR/IDONT-PANEL-main/install.sh" --database postgresql && rm -rf "$TMP_DIR"',
    },
    "mysql": {
        "label": {"en": "MySQL", "fa": "MySQL", "ru": "MySQL"},
        "desc": {"en": "Install IDONT-PANEL from its release package and select MySQL during setup.", "fa": "بسته انتشار IDONT-PANEL را نصب کنید و هنگام نصب MySQL را انتخاب کنید.", "ru": "Install IDONT-PANEL and select MySQL."},
        "cmd": 'TMP_DIR="$(mktemp -d)" && curl -fsSL https://codeload.github.com/durwinam/IDONT-PANEL/tar.gz/refs/heads/main | tar -xz -C "$TMP_DIR" && sudo bash "$TMP_DIR/IDONT-PANEL-main/install.sh" --database mysql && rm -rf "$TMP_DIR"',
    },
    "mariadb": {
        "label": {"en": "MariaDB", "fa": "MariaDB", "ru": "MariaDB"},
        "desc": {"en": "Install IDONT-PANEL from its release package and select MariaDB during setup.", "fa": "بسته انتشار IDONT-PANEL را نصب کنید و هنگام نصب MariaDB را انتخاب کنید.", "ru": "Install IDONT-PANEL and select MariaDB."},
        "cmd": 'TMP_DIR="$(mktemp -d)" && curl -fsSL https://codeload.github.com/durwinam/IDONT-PANEL/tar.gz/refs/heads/main | tar -xz -C "$TMP_DIR" && sudo bash "$TMP_DIR/IDONT-PANEL-main/install.sh" --database mariadb && rm -rf "$TMP_DIR"',
    },
    "sqlite": {
        "label": {"en": "SQLite", "fa": "SQLite", "ru": "SQLite"},
        "desc": {"en": "Install IDONT-PANEL from its release package and select SQLite during setup.", "fa": "بسته انتشار IDONT-PANEL را نصب کنید و هنگام نصب SQLite را انتخاب کنید.", "ru": "Install IDONT-PANEL and select SQLite."},
        "cmd": 'TMP_DIR="$(mktemp -d)" && curl -fsSL https://codeload.github.com/durwinam/IDONT-PANEL/tar.gz/refs/heads/main | tar -xz -C "$TMP_DIR" && sudo bash "$TMP_DIR/IDONT-PANEL-main/install.sh" --database sqlite && rm -rf "$TMP_DIR"',
    },
}

OWNER_TEMP_KEY_CMD = "sudo idontpanel cli generate-temp-key"
SSH_TUNNEL_CMD = "ssh -L 8000:localhost:8000 user@serverip"


def can_convert_databases(source_db: str | None, target_db: str | None) -> bool:
    """Return whether the supported source engine can be copied to the installed target engine."""
    if not source_db or not target_db:
        return False
    if source_db == target_db:
        return True
    soft = {source_db, target_db}
    if soft <= {"mysql", "mariadb"} or soft <= {"postgresql", "timescaledb"}:
        return True
    engines = {"sqlite", "mysql", "mariadb", "postgresql", "timescaledb"}
    if source_db not in engines or target_db not in engines:
        return False
    return True


PANELS: dict[str, PanelInfo] = {
    "marzban": PanelInfo(
        id="marzban",
        name={"en": "Marzban", "fa": "Marzban", "ru": "Marzban"},
        icon="🛡️",
        support_level="full",
        subscription_mode="native",
        description={
            "en": "Migrate Marzban to an already-installed IDONT-PANEL. Upload backup; source DB is auto-detected.",
            "fa": "مهاجرت Marzban به IDONT-PANEL نصب‌شده. بکاپ آپلود کنید؛ نوع DB مبدأ خودکار تشخیص داده می‌شود.",
            "ru": "Миграция Marzban в установленный IDONT-PANEL. Загрузите копию; БД источника определяется автоматически.",
        },
        warnings={
            "en": [
                "IDONT-PANEL MUST be installed on this server BEFORE running this wizard.",
                "Upload Marzban backup (ZIP or separate files) — source DB is detected automatically.",
                "Select the database you chose during IDONT-PANEL install (may differ from Marzban).",
                "Cross-DB uses two-phase engine: upgrade source to head, then copy head→head (users, hosts, inbounds, admins and settings are copied in full; very large usage history tables may be skipped to keep the upgrade fast).",
            ],
            "fa": [
                "IDONT-PANEL باید قبل از اجرای این ویزارد روی سرور نصب شده باشد.",
                "بکاپ Marzban را آپلود کنید — نوع DB مبدأ خودکار تشخیص داده می‌شود.",
                "دیتابیسی را انتخاب کنید که هنگام نصب IDONT-PANEL انتخاب کردید (ممکن است با Marzban فرق داشته باشد).",
                "مهاجرت بین DB با موتور دو‌فازی: ارتقا به head سپس کپی هم‌تراز — کاربران، هاست‌ها، اینباند‌ها، ادمین‌ها و تنظیمات کامل منتقل می‌شوند؛ جدول‌های بسیار بزرگ تاریخچهٔ مصرف ممکن است برای سرعت ارتقا رد شوند.",
            ],
            "ru": [
                "IDONT-PANEL ДОЛЖЕН быть установлен ДО запуска мастера.",
                "Загрузите копию Marzban — БД источника определяется автоматически.",
                "Выберите БД, которую указали при установке IDONT-PANEL.",
                "Смена СУБД двухфазным движком: upgrade до head, затем копирование head→head (пользователи, хосты, инбаунды, админы и настройки копируются полностью; очень большие таблицы истории трафика могут быть пропущены).",
            ],
        },
        prerequisites=PanelPrerequisites(
            pasarguard_required=True,
            pasarguard_required_before=True,
            source_panel_required=False,
            source_panel_required_before=False,
            install_notes={
                "en": "1) Install IDONT-PANEL manually (choose database during install). 2) Upload Marzban backup in wizard.",
                "fa": "۱) IDONT-PANEL را دستی نصب کنید (دیتابیس را در نصب انتخاب کنید). ۲) بکاپ Marzban را در ویزارد آپلود کنید.",
                "ru": "1) Установите IDONT-PANEL вручную. 2) Загрузите копию Marzban в мастере.",
            },
        ),
        supported_source_dbs=["sqlite", "mysql", "mariadb"],
    ),

    "3x-ui": PanelInfo(
        id="3x-ui",
        name={"en": "Sanaei / 3x-ui", "fa": "ثنایی / 3x-ui", "ru": "Sanaei / 3x-ui"},
        icon="📡",
        support_level="full",
        subscription_mode="redirect",
        description={
            "en": "Migrates inbounds, users, admin, hosts and groups. Old and new 3X-UI DBs auto-detected. Old subscription URLs work via redirect.",
            "fa": "انتقال inbound، کاربر، ادمین، هاست و گروه. دیتابیس قدیم/جدید 3X-UI خودکار تشخیص داده می‌شود. لینک‌های قدیمی با ریدایرکت کار می‌کنند.",
            "ru": "Миграция inbound, пользователей, админа, hosts и groups. Старая/новая БД 3X-UI определяется автоматически. Старые ссылки — через redirect.",
        },
        warnings={
            "en": [
                "To keep old subscription links working and set up redirect, disable your previous panel BEFORE starting migration.",
                "IDONT-PANEL MUST be installed on this server BEFORE migration.",
                "SQLite only (x-ui.db).",
                "TLS/SSL certificates are NOT migrated — configure certificates again in IDONT-PANEL.",
            ],
            "fa": [
                "برای ثابت ماندن لینک‌های قدیمی و راه‌اندازی ریدایرکت، قبل از شروع مهاجرت پنل قبلی خود را غیرفعال کنید.",
                "IDONT-PANEL باید قبل از مهاجرت روی این سرور نصب باشد.",
                "فقط SQLite (x-ui.db).",
                "سرتیفیکیت‌های TLS/SSL منتقل نمی‌شوند — بعداً در IDONT-PANEL دوباره تنظیم کنید.",
            ],
            "ru": [
                "Чтобы сохранить старые ссылки подписки и настроить redirect, ОТКЛЮЧИТЕ предыдущую панель ДО начала миграции.",
                "IDONT-PANEL ДОЛЖЕН быть установлен ДО миграции.",
                "Только SQLite (x-ui.db).",
                "TLS/SSL сертификаты НЕ переносятся — настройте их снова в IDONT-PANEL.",
            ],
        },
        prerequisites=PanelPrerequisites(
            pasarguard_required=True,
            pasarguard_required_before=True,
            source_panel_required=False,
            source_panel_required_before=False,
            install_notes={
                "en": "Step 1: Install IDONT-PANEL (empty, fresh install). Step 2: Upload x-ui.db from your 3X-UI server.",
                "fa": "مرحله ۱: IDONT-PANEL را نصب کنید. مرحله ۲: فایل x-ui.db را از سرور 3X-UI آپلود کنید.",
                "ru": "Шаг 1: Установите IDONT-PANEL. Шаг 2: Загрузите x-ui.db с сервера 3X-UI.",
            },
        ),
        supported_source_dbs=["sqlite"],
    ),

    "hiddify": PanelInfo(
        id="hiddify",
        name={"en": "Hiddify Manager", "fa": "Hiddify Manager", "ru": "Hiddify Manager"},
        icon="🔮",
        support_level="partial",
        subscription_mode="redirect",
        enabled=True,
        coming_soon=False,
        description={
            "en": "Users + subscription redirect only. JSON → group hiddify-test → same UUIDs → pg-redirect. Inbounds/proxies/admins are NOT migrated.",
            "fa": "فقط کاربران + ریدایرکت اشتراک. JSON → گروه hiddify-test → همان UUID → pg-redirect. اینباند/پروکسی/ادمین منتقل نمی‌شود.",
            "ru": "Только пользователи + redirect. JSON → группа hiddify-test → те же UUID → pg-redirect. Inbound/proxy/admins НЕ переносятся.",
        },
        warnings={
            "en": [
                "Scope is users + old-link redirect only — configure inbounds/proxies yourself in IDONT-PANEL.",
                "Creates group hiddify-test; imports users with preserved UUID; redirects like 3x-ui.",
                "Trojan passwords come from the export when present; otherwise they are derived from UUID (clients may need update).",
                "IDONT-PANEL MUST be installed before migration (any DB engine).",
                "Upload Hiddify JSON Export backup (or use live panel / current.json on this server).",
                "Previous user links keep working via pg-redirect on port 443 (and Hiddify tls_ports).",
                "Uses Hiddify SSL certs from /opt/hiddify-manager/ssl when present so old domains keep working.",
                "Create the IDONT-PANEL owner account before migration (admins are not migrated).",
            ],
            "fa": [
                "محدوده فقط کاربران + ریدایرکت لینک قدیمی است — اینباند/پروکسی را خودتان در پاسارگارد بسازید.",
                "گروه hiddify-test ساخته می‌شود؛ کاربران با حفظ UUID وارد می‌شوند؛ ریدایرکت مثل 3x-ui.",
                "رمز Trojan اگر در export باشد همان استفاده می‌شود؛ وگرنه از UUID ساخته می‌شود (کلاینت ممکن است آپدیت بخواهد).",
                "IDONT-PANEL باید قبل از مهاجرت نصب باشد (هر نوع دیتابیس).",
                "بکاپ JSON Export هیدیفای را آپلود کنید (یا پنل زنده / current.json روی همین سرور).",
                "لینک‌های قبلی کاربران با pg-redirect روی پورت 443 (و tls_ports هیدیفای) کار می‌کنند.",
                "اگر موجود باشد از سرتیفیکیت‌های /opt/hiddify-manager/ssl استفاده می‌شود تا دامنه قدیمی بماند.",
                "قبل از مهاجرت حساب Owner پاسارگارد را بسازید (ادمین‌ها منتقل نمی‌شوند).",
            ],
            "ru": [
                "Область: только пользователи + redirect старых ссылок — inbound/proxy настройте в IDONT-PANEL.",
                "Создаётся группа hiddify-test; пользователи с UUID; redirect как 3x-ui.",
                "Пароли Trojan берутся из export при наличии; иначе из UUID (клиентам может понадобиться обновление).",
                "IDONT-PANEL должен быть установлен заранее (любая СУБД).",
                "Загрузите JSON Export Hiddify (или live / current.json на этом сервере).",
                "Старые ссылки работают через pg-redirect на 443 (и tls_ports Hiddify).",
                "При наличии берутся сертификаты /opt/hiddify-manager/ssl для старых доменов.",
                "Создайте owner IDONT-PANEL до миграции (админы не переносятся).",
            ],
        },
        prerequisites=PanelPrerequisites(
            pasarguard_required=True,
            pasarguard_required_before=True,
            source_panel_required=False,
            source_panel_required_before=False,
            install_notes={
                "en": "1) Install IDONT-PANEL and create owner. 2) Upload Hiddify JSON Export. Old links redirect automatically.",
                "fa": "۱) IDONT-PANEL را نصب و Owner بسازید. ۲) بکاپ JSON هیدیفای را آپلود کنید. لینک‌های قبلی خودکار ریدایرکت می‌شوند.",
                "ru": "1) Установите IDONT-PANEL и создайте owner. 2) Загрузите JSON Export Hiddify. Старые ссылки редиректятся автоматически.",
            },
        ),
        supported_source_dbs=["mysql", "mariadb"],
    ),

    "pasarguard": PanelInfo(
        id="pasarguard",
        name={"en": "Original PasarGuard", "fa": "PasarGuard اصلی", "ru": "Оригинальный PasarGuard"},
        icon="🔄",
        support_level="full",
        subscription_mode="native",
        show_in_migrate=True,
        enabled=True,
        description={
            "en": "Migrate a full backup from the original PasarGuard panel into an installed IDONT-PANEL destination.",
            "fa": "مهاجرت بکاپ کامل پنل اصلی PasarGuard به IDONT-PANEL نصب‌شده.",
            "ru": "Миграция полной копии оригинального PasarGuard в установленный IDONT-PANEL.",
        },
        warnings={
            "en": [
                "IDONT-PANEL MUST already be installed and running as the destination.",
                "Upload a full backup from the original PasarGuard source.",
                "Original PasarGuard backups are migration inputs, never accepted by IDONT-PANEL Restore Center.",
            ],
            "fa": [
                "IDONT-PANEL باید از قبل به‌عنوان مقصد نصب و در حال اجرا باشد.",
                "بکاپ کامل پنل اصلی PasarGuard را بارگذاری کنید.",
                "بکاپ پنل اصلی فقط ورودی مهاجرت است و در Restore Center پذیرفته نمی‌شود.",
            ],
            "ru": [
                "IDONT-PANEL должен быть установлен как целевая панель.",
                "Загрузите полную копию оригинального PasarGuard.",
                "Копии оригинального PasarGuard принимаются только для миграции.",
            ],
        },
        prerequisites=PanelPrerequisites(
            pasarguard_required=True,
            pasarguard_required_before=True,
            source_panel_required=False,
            source_panel_required_before=False,
            install_notes={
                "en": "Install IDONT-PANEL first, then upload a full original PasarGuard backup.",
                "fa": "ابتدا IDONT-PANEL را نصب کنید، سپس بکاپ کامل پنل اصلی را بارگذاری کنید.",
                "ru": "Сначала установите IDONT-PANEL, затем загрузите полную копию оригинального PasarGuard.",
            },
        ),
        supported_source_dbs=["sqlite", "mysql", "mariadb", "postgresql", "timescaledb"],
    ),
}

DATABASE_TYPES = {
    "sqlite": {"name": {"en": "SQLite", "fa": "SQLite", "ru": "SQLite"}},
    "mysql": {"name": {"en": "MySQL", "fa": "MySQL", "ru": "MySQL"}},
    "mariadb": {"name": {"en": "MariaDB", "fa": "MariaDB", "ru": "MariaDB"}},
    "postgresql": {"name": {"en": "PostgreSQL", "fa": "PostgreSQL", "ru": "PostgreSQL"}},
    "timescaledb": {"name": {"en": "TimescaleDB (recommended)", "fa": "TimescaleDB (توصیه‌شده)", "ru": "TimescaleDB (рекомендуется)"}},
}

TARGET_DB_RECOMMENDATIONS = {
    "sqlite": ["timescaledb", "postgresql", "mysql", "mariadb", "sqlite"],
    "mysql": ["mysql", "mariadb", "timescaledb", "postgresql"],
    "mariadb": ["mariadb", "mysql", "timescaledb", "postgresql"],
    "postgresql": ["postgresql", "timescaledb", "mysql", "mariadb"],
    "timescaledb": ["timescaledb", "postgresql", "mysql", "mariadb"],
}

SUBSCRIPTION_LABELS = {
    "native": {"en": "Links preserved", "fa": "لینک‌ها حفظ می‌شوند", "ru": "Ссылки сохраняются"},
    "redirect": {"en": "Links preserved via redirect", "fa": "لینک‌ها با redirect حفظ می‌شوند", "ru": "Ссылки через redirect"},
    "changed": {"en": "Links will change", "fa": "لینک‌ها تغییر می‌کنند", "ru": "Ссылки изменятся"},
}

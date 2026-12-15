<p align="center">
  <img src="dashboard/public/statics/favicon/idont-panel-logo.png" alt="لوگوی IDONT PANEL" width="148">
</p>

<h1 align="center">🚀 IDONT PANEL</h1>
<p align="center"><strong>مدیریت حرفه‌ای زیرساخت پروکسی، کاربران و نودها</strong></p>
<p align="center">
  <a href="./README.md">🇬🇧 English</a> ·
  <a href="./README-fa.md">🇮🇷 فارسی</a> ·
  <a href="./README-zh-cn.md">🇨🇳 简体中文</a> ·
  <a href="./README-ru.md">🇷🇺 Русский</a>
</p>
<p align="center">
  <a href="https://github.com/durwinam/IDONT-PANEL"><img src="https://img.shields.io/badge/GitHub-IDONT--PANEL-181717?style=flat-square&logo=github" alt="GitHub"></a>
  <img src="https://img.shields.io/badge/Version-0.6.8-2563eb?style=flat-square" alt="نسخه 0.6.8">
  <img src="https://img.shields.io/badge/License-see%20LICENSE-lightgrey?style=flat-square" alt="مجوز">
  <a href="https://t.me/idontProjectGP"><img src="https://img.shields.io/badge/Telegram-Community-26A5E4?style=flat-square&logo=telegram" alt="تلگرام"></a>
</p>

---

## 📖 معرفی

**IDONT PANEL** یک پنل تحت وب برای مدیریت کاربران پروکسی، اینباندها، نودها و ارائه اشتراک است. پروژه از بک‌اند Python، داشبورد React، مهاجرت‌های دیتابیس، رابط خط فرمان و نصب‌کننده اختصاصی تشکیل شده است. پروژه **IDONT NODE** به‌صورت جداگانه منتشر و نصب می‌شود.

## ✨ قابلیت‌های کلیدی

- **مدیریت چندنودی (Multi-Node):** مدیریت نودهای متصل و منابع آن‌ها از طریق یک پنل مرکزی.
- **آمار اینباند و ترافیک:** مشاهده مصرف هر Inbound، محاسبه Upload و Download و پشتیبانی از ضریب محاسبه ترافیک.
- **مدیریت کاربران و اشتراک‌ها:** مدیریت کاربران، حجم، تاریخ انقضا، لینک اشتراک و QR Code.
- **مدیریت چند ادمین و RBAC:** تعریف نقش‌ها، سطح دسترسی و محدوده گروه‌های مجاز هر ادمین.
- **هاست‌های من (My Hosts):** مالک پنل می‌تواند هاست اختصاصی ادمین‌ها را مدیریت کند و قابلیت My Hosts را برای هر ادمین جداگانه فعال یا غیرفعال کند.
- **مدیریت Telegram MTProto:** مدیریت چند کلاینت MTProto با لینک و QR اختصاصی، فعال/غیرفعال‌سازی، حجم، انقضا و آمار ترافیک.
- **مدیریت پروفایل‌های WARP:** مدیریت پروفایل‌های WARP از طریق یکپارچگی پنل و نود.
- **قالب VIP TEMPLATE:** تم Graphite & Coral در کنار سایر گزینه‌های ظاهری.
- **ابزارهای عملیاتی:** CLI، بررسی سلامت سرویس، استقرار Docker Compose و فرایندهای نصب و به‌روزرسانی دارای کنترل‌های پشتیبان‌گیری.
- **چندزبانه:** داشبورد با زبان‌های فارسی، انگلیسی، روسی و چینی.

قابلیت‌های در دسترس هر نصب به نودهای متصل، تنظیمات فعال و پروتکل‌های پیکربندی‌شده بستگی دارد.

## 🚀 راهنمای نصب از مخزن GitHub

دستورات زیر سورس پنل را مستقیماً از مخزن خودمان یعنی `durwinam/IDONT-PANEL` دریافت می‌کنند و نصب‌کننده، پنل را از همان سورس می‌سازد.

> نکته فنی: برای بخش‌های مشترک فرایند نصب، اسکریپت از نسخه مشخص و Pin‌شده کتابخانه‌ها و قالب‌های Docker Compose پروژه اصلی PasarGuard نیز استفاده می‌کند؛ اما سورس اصلی پنل از مخزن IDONT PANEL دریافت می‌شود.

### دریافت آخرین سورس شاخه main

این بلوک را در ترمینال سرور لینوکسی اجرا کنید:

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```

نصب‌کننده سورس را بررسی می‌کند، پیش‌نیازها را آماده می‌کند، دیتابیس انتخابی را پیکربندی می‌کند و پنل را با Docker Compose راه‌اندازی می‌کند.

مسیرهای پیش‌فرض:
- سورس و فایل‌های برنامه: `/opt/idontpanel`
- داده‌های پایدار: `/var/lib/idontpanel`
- پورت پیش‌فرض پنل: `8000`

### انتخاب دیتابیس

هرکدام از دستورهای زیر را پس از دریافت و استخراج سورس، از داخل پوشه پروژه اجرا کنید:

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database sqlite
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mysql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mariadb
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database postgresql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```

برای نصب‌هایی که داده‌های آماری زمان‌محور ترافیک ذخیره می‌کنند، می‌توان از **TimescaleDB** استفاده کرد. SQLite نیز برای نصب‌های سبک در دسترس است.

### تنظیم SSL، پورت و مسیر نصب

```bash
# پیکربندی تعاملی SSL
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl

# دریافت گواهی برای دامنه
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-domain panel.example.com

# دریافت گواهی برای IP
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-ip 203.0.113.10

# غیرفعال‌کردن SSL؛ مناسب تست کنترل‌شده یا استفاده پشت Reverse Proxy
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --no-ssl

# تعیین پورت پنل و پورت TCP دوم برای اشتراک
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --port 8000 --subscription-port 2096

# تعیین مسیر برنامه و داده‌ها
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
  --app-dir /opt/idontpanel --data-dir /var/lib/idontpanel
```

دامنه و IP نمونه را با مقادیر واقعی سرور خود جایگزین کنید. پورت دوم اشتراک باید با پورت اصلی پنل متفاوت باشد.

### ⚠️ نصب پاک (Clean Install) — مخرب

گزینه `--clean-install` برای نصب کاملاً تازه است و پس از تأیید نصب‌کننده، اطلاعات نصب قبلی پنل از جمله فایل `.env`، دیتابیس و فایل‌های پایدار پنل را حذف می‌کند. این کار ممکن است کاربران، تنظیمات و گواهی‌های ذخیره‌شده در داده‌های پنل را برای همیشه از بین ببرد.

**قبل از اجرای این دستور، از دیتابیس، فایل `.env`، کلید رمزنگاری و مسیر داده‌ها نسخه پشتیبان تهیه و صحت آن را بررسی کنید.**

```bash
sudo bash install.sh --local-source --clean-install --database timescaledb
```

این دستور برای به‌روزرسانی معمولی نیست.

## 🔄 به‌روزرسانی پنل

پس از نصب، از دستور مدیریتی نصب‌شده استفاده کنید:

```bash
sudo idontpanel status
sudo idontpanel update
sudo idontpanel logs
sudo idontpanel restart
sudo idontpanel cli generate-temp-key
```

به‌روزرسانی‌کننده شاخه `main` مخزن را برای یافتن سورس کامل بررسی می‌کند و در صورت در دسترس بودن از آن استفاده می‌کند؛ در غیر این صورت امکان استفاده از سورس بسته فعلی وجود دارد. فرایند آپدیت شامل بررسی‌های اولیه و سازوکارهای بازگشت در صورت شکست است.

پیش از به‌روزرسانی از دیتابیس، فایل `.env`، کلید رمزنگاری و داده‌های پایدار نسخه پشتیبان قابل‌بازیابی تهیه کنید. سرویس‌های **IDONT NODE** جداگانه مدیریت می‌شوند و با آپدیت پنل تغییر نمی‌کنند.

## 👑 ساخت حساب Owner

برای تولید کلید موقت یک‌بارمصرف دستور زیر را اجرا کنید:

```bash
sudo idontpanel cli generate-temp-key
```

در صفحه ورود داشبورد، کلید را وارد کنید و فرایند ساخت حساب Owner را ادامه دهید. این کلید محرمانه است و نباید منتشر شود.

## 🌐 دسترسی به داشبورد

پس از تنظیم دامنه و SSL:

```text
https://YOUR_DOMAIN:8000/dashboard/
```

برای دسترسی آزمایشی از طریق SSH:

```bash
ssh -L 8000:localhost:8000 user@SERVER_IP
```

سپس آدرس `http://localhost:8000/dashboard/` را باز کنید. با بسته‌شدن نشست SSH تونل نیز قطع می‌شود.

## 📁 ساختار مخزن

در ریشه مخزن، سورس کامل پنل قرار دارد؛ از جمله `install.sh`، `update.sh`، Dockerfileها، فایل `uv.lock`، پوشه‌های `app/` و `dashboard/`، مهاجرت‌های دیتابیس، تست‌ها و اسکریپت‌های کمکی. سورس **IDONT NODE** در مخزن جداگانه نگهداری می‌شود.

## 💬 پشتیبانی و مشارکت

- **مخزن و انتشارها:** [github.com/durwinam/IDONT-PANEL](https://github.com/durwinam/IDONT-PANEL)
- **گروه تلگرام:** [t.me/idontProjectGP](https://t.me/idontProjectGP)

هنگام گزارش مشکل، نسخه پنل، لاگ مرتبط و مراحل بازتولید خطا را ارسال کنید. رمز عبور، توکن API، کلید خصوصی، فایل `.env` یا بکاپ بدون حذف اطلاعات محرمانه را منتشر نکنید.

---

<p align="center"><strong>ساخته‌شده با دقت توسط Durwinam · IDONT PROJECT</strong></p>

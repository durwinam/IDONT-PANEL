<p align="center"><img src="docs/banner.svg" alt="IDONT PANEL" width="100%"></p>

<p align="center">
  <img src="dashboard/public/statics/favicon/idont-panel-logo.png" alt="IDONT PANEL logo" width="120">
</p>

<h1 align="center">🚀 IDONT PANEL</h1>
<p align="center"><strong>یک پنل برای کاربران، نودها و همه‌ی مسیرهای خروجی</strong></p>
<p align="center">
  <a href="./README.md">🇬🇧 English</a> ·
  <a href="./README-fa.md">🇮🇷 فارسی</a> ·
  <a href="./README-zh-cn.md">🇨🇳 简体中文</a> ·
  <a href="./README-ru.md">🇷🇺 Русский</a>
</p>
<p align="center">
  <a href="https://github.com/durwinam/IDONT-PANEL"><img src="https://img.shields.io/badge/GitHub-IDONT--PANEL-181717?style=flat-square&logo=github" alt="GitHub"></a>
  <img src="https://img.shields.io/badge/Panel-0.8.1-2563eb?style=flat-square" alt="Panel 0.8.1">
  <img src="https://img.shields.io/badge/Node-0.4.0-059669?style=flat-square" alt="Node 0.4.0">
  <img src="https://img.shields.io/badge/License-see%20LICENSE-lightgrey?style=flat-square" alt="License">
  <a href="https://t.me/idontProjectGP"><img src="https://img.shields.io/badge/Telegram-Community-26A5E4?style=flat-square&logo=telegram" alt="Telegram"></a>
</p>

---

<div dir="rtl">

**IDONT PANEL** یک پنل تحت وب برای مدیریت کاربران پروکسی، اینباندها، نودها و سابسکریپشن است. [IDONT NODE](https://github.com/durwinam/IDONT-NODE) جداگانه نصب می‌شود.

## ✨ قابلیت‌ها

### 🌍 خروجی با یک کلیک

| خروجی | شما چه می‌کنید | پنل چه می‌کند |
|---|---|---|
| ☁️ **WARP** | اینباندها را انتخاب می‌کنید | حساب ثبت و کلیدها خودکار پر می‌شوند |
| 🛡️ **NordVPN** | توکن می‌دهید و کشور را انتخاب می‌کنید | خروجی NordLynx (وایرگارد) ساخته می‌شود و توکن ذخیره نمی‌شود |
| 📡 **سایفون** | اینباندها را انتخاب می‌کنید | ترافیک به سایفون روی نود می‌رود (نود 0.4.0) |

مسیر: **هسته‌ها ← خروجی**. خروجی و قانون روتینگ با هم ساخته می‌شوند؛ برای اعمال، هسته را ذخیره کنید.

### ⚡ پینگ لحظه‌ای خروجی
روی **Ping** هر ردیف یا **Test all** بزنید تا نود همان لحظه تست کند.

### 🖥️ نودها و ترافیک
- مدیریت چند نود از یک پنل، با پروفایل WARP جدا برای هر نود.
- مصرف هر اینباند، آمار آپلود و دانلود و ضریب مصرف.

### 👥 کاربران و ادمین‌ها
- حجم، تاریخ انقضا، لینک سابسکریپشن، کد QR و HWID.
- سطح دسترسی، محدوده‌ی گروه، ساب‌اپراتور و **هاست‌های من** برای هر ادمین.
- ورود با Passkey و کلید API.

### ✈️ پروکسی تلگرام (MTProto)
چند کلاینت، هرکدام با لینک و QR، وضعیت، حجم و انقضای خودش.

### 🎨 ظاهر و نگهداری
تم **VIP TEMPLATE**، داشبورد چهارزبانه، ابزار بکاپ، بررسی سلامت، CLI و Docker Compose.

> قابلیت‌های در دسترس به نودها، تنظیمات و پروتکل‌های شما بستگی دارد.

## 📦 نصب

روی سرور لینوکس پشتیبانی‌شده اجرا کنید:

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```

مسیر برنامه `/opt/idontpanel`، داده‌ها `/var/lib/idontpanel` و پورت پیش‌فرض `8000` است. نصب‌کننده از اجزای پین‌شده‌ی پروژه‌ی اسکریپت PasarGuard هم استفاده می‌کند.

<details><summary><b>🗄️ انتخاب دیتابیس</b></summary>

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database sqlite
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mysql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mariadb
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database postgresql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```
</details>

<details><summary><b>🔒 گواهی SSL، پورت و مسیرها</b></summary>

```bash
# تنظیم تعاملی SSL
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl
# گواهی برای دامنه
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-domain panel.example.com
# گواهی برای آی‌پی
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --ssl-ip 203.0.113.10
# بدون SSL (تست یا ریورس‌پروکسی)
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --no-ssl
# پورت پنل و سابسکریپشن (متفاوت باشند)
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb --port 8000 --subscription-port 2096
# مسیر دلخواه
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb \
  --app-dir /opt/idontpanel --data-dir /var/lib/idontpanel
```
</details>

<details><summary><b>⚠️ نصب تمیز (داده‌ها پاک می‌شوند)</b></summary>

دیتابیس، `.env` و فایل‌های پنل شامل کاربران و گواهی‌ها حذف می‌شوند. اول بکاپ بگیرید. این دستور برای آپدیت نیست.

```bash
sudo bash install.sh --local-source --clean-install --database timescaledb
```
</details>

## 🔑 ساخت اولین مالک (تمپ کی)

**۱.** روی سرور کلید بسازید:

```bash
sudo idontpanel cli generate-temp-key
```

**۲.** مقدار `Temp key` را کپی کنید. فقط **یک بار** قابل استفاده است و **۵ دقیقه** اعتبار دارد.

**۳.** آدرس `https://YOUR_DOMAIN:8000/dashboard/` را باز کنید، در صفحه‌ی ورود وارد بخش تنظیم مالک شوید و کلید را بچسبانید.

**۴.** گزینه‌ی ساخت را انتخاب کنید و نام کاربری و رمز بدهید.

با همین نوع کلید می‌توانید **رمز مالک را ریست کنید**، **یک ادمین را مالک کنید** یا **مالک را حذف کنید**. آن را به کسی ندهید.

هنوز دامنه ندارید؟ تونل SSH بزنید و `http://localhost:8000/dashboard/` را باز کنید:

```bash
ssh -L 8000:localhost:8000 user@SERVER_IP
```

## 🔄 آپدیت

**۱.** از دیتابیس، `.env`، کلید رمزنگاری و پوشه‌ی داده بکاپ بگیرید.

**۲.** پنل را آپدیت کنید:

```bash
sudo idontpanel update
```

**۳.** وضعیت را بررسی کنید:

```bash
sudo idontpanel status
sudo idontpanel logs
sudo idontpanel restart
```

آپدیتر در صورت امکان از سورس کامل شاخه‌ی `main` و در غیر این صورت از سورس همراه استفاده می‌کند، همراه با بررسی اولیه و محافظت بازگشت.

**نود:** آپدیت پنل به نودها دست نمی‌زند. روی سرور هر نود (به جای `itp-node` نام نود خودتان):

```bash
sudo update itp-node
```

**سایفون روی نود** (فقط x86_64؛ فایل کانفیگ سایفون را خودتان تهیه می‌کنید). از داخل پوشه‌ی سورس نود:

```bash
sudo bash install.sh --psiphon-config /path/psiphon.json --psiphon-country DE
```

## 💬 پشتیبانی

- **سورس و نسخه‌ها:** [github.com/durwinam/IDONT-PANEL](https://github.com/durwinam/IDONT-PANEL)
- **تلگرام:** [t.me/idontProjectGP](https://t.me/idontProjectGP)

هنگام گزارش مشکل نسخه، لاگ و مراحل بازتولید را بفرستید. رمز، توکن، کلید، فایل `.env` یا بکاپ منتشر نکنید.

</div>

---

<p align="center"><strong>Built with care by Durwinam · IDONT PROJECT</strong></p>

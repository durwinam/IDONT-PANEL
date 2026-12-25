"""PasarGuard panel access URL and structured post-install guide."""

from __future__ import annotations

import ipaddress
import os
import re
import socket
import urllib.request

from app.config import PASARGUARD_ENV
from app.services.env_migration import read_env_var
from app.services.prerequisites import is_pasarguard_installed, get_pasarguard_db_type, get_pasarguard_env_summary
from app.services.env_migration import public_env_summary


def _server_ip() -> str:
    """Resolve the server's externally reachable IPv4 address when possible.

    Prefer an explicit operator override, then a globally-routable interface
    address, then a small external-IP check (useful on NAT VPS networks).
    Never silently present loopback as the server's public address.
    """
    for key in ("PGP_PUBLIC_IP", "PG_MIGRATOR_PUBLIC_IP", "SERVER_PUBLIC_IP", "PUBLIC_IP"):
        candidate = (os.environ.get(key) or "").strip()
        try:
            parsed = ipaddress.ip_address(candidate)
            if parsed.version == 4 and not parsed.is_loopback and not parsed.is_unspecified:
                return str(parsed)
        except ValueError:
            continue

    route_ip = ""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("1.1.1.1", 80))
            route_ip = sock.getsockname()[0]
        parsed = ipaddress.ip_address(route_ip)
        if parsed.version == 4 and parsed.is_global:
            return str(parsed)
    except Exception:
        route_ip = ""

    # A NAT-based VPS may only expose a private interface address locally.
    # Ask a plain-text IP endpoint for the NAT egress address in that case.
    for endpoint in ("https://api.ipify.org", "https://checkip.amazonaws.com"):
        try:
            request = urllib.request.Request(endpoint, headers={"User-Agent": "ITP-Migrator/1.5.15"})
            with urllib.request.urlopen(request, timeout=2.5) as response:
                candidate = response.read(64).decode("ascii", errors="ignore").strip()
            parsed = ipaddress.ip_address(candidate)
            if parsed.version == 4 and parsed.is_global:
                return str(parsed)
        except Exception:
            continue

    # Keep a non-loopback local address as a last resort; it is more useful
    # than 127.0.0.1, but callers should flag that public routing may need an
    # explicit PGP_PUBLIC_IP override or provider-side NAT configuration.
    if route_ip:
        return route_ip
    return "127.0.0.1"


def _read_env() -> str:
    if PASARGUARD_ENV.exists():
        return PASARGUARD_ENV.read_text(encoding="utf-8", errors="ignore")
    return ""


def _has_ssl(env_text: str) -> bool:
    cert = read_env_var(env_text, "UVICORN_SSL_CERTFILE")
    key = read_env_var(env_text, "UVICORN_SSL_KEYFILE")
    return bool(cert and key and not str(cert).startswith("#") and not str(key).startswith("#"))


def _looks_like_ip(host: str | None) -> bool:
    if not host:
        return False
    return bool(re.match(r"^\d{1,3}(?:\.\d{1,3}){3}$", host.strip()))


def _hostname_from_url(val: str) -> str | None:
    from urllib.parse import urlparse

    raw = (val or "").strip()
    if not (raw.startswith("http://") or raw.startswith("https://")):
        return None
    host = urlparse(raw).hostname or ""
    if host and "." in host and host not in ("localhost", "127.0.0.1") and not _looks_like_ip(host):
        return host
    return None


def _guess_domain(env_text: str) -> str | None:
    for key in (
        "SUBSCRIPTION_URL_PREFIX",
        "XRAY_SUBSCRIPTION_URL_PREFIX",
        "XRAY_SUBSCRIPTION_URL",
        "SUBSCRIPTION_URL",
        "PUBLIC_URL",
        "UVICORN_PUBLIC_URL",
        "ALLOWED_ORIGINS",
    ):
        raw = read_env_var(env_text, key) or ""
        if key == "ALLOWED_ORIGINS":
            for part in re.split(r"[\s,]+", raw):
                host = _hostname_from_url(part.strip().rstrip("/"))
                if host:
                    return host
            continue
        host = _hostname_from_url(raw.strip().rstrip("/"))
        if host:
            return host
    cert = read_env_var(env_text, "UVICORN_SSL_CERTFILE") or ""
    m = re.search(r"/certs/([^/]+)/", cert.replace("\\", "/"))
    if m and "." in m.group(1) and m.group(1) != "ip" and not _looks_like_ip(m.group(1)):
        return m.group(1)
    return None


def resolve_pasarguard_public_base(env_text: str | None = None) -> str:
    """Public PasarGuard base URL (no trailing slash): domain preferred, else IP.

    Used for subscription redirect targets and related links. Prefer explicit
    subscription/public URL keys, then cert/ALLOWED_ORIGINS domain, then IP.
    """
    text = env_text if env_text is not None else _read_env()
    for key in (
        "SUBSCRIPTION_URL_PREFIX",
        "XRAY_SUBSCRIPTION_URL_PREFIX",
        "XRAY_SUBSCRIPTION_URL",
        "SUBSCRIPTION_URL",
        "PUBLIC_URL",
        "UVICORN_PUBLIC_URL",
    ):
        val = (read_env_var(text, key) or "").strip().rstrip("/")
        if val.startswith("http://") or val.startswith("https://"):
            if val.endswith("/sub"):
                val = val[:-4]
            return val.rstrip("/")

    port = (read_env_var(text, "UVICORN_PORT") or "8000").strip() or "8000"
    scheme = "https" if _has_ssl(text) else "http"
    host = _guess_domain(text) or _server_ip()
    return f"{scheme}://{host}:{port}"


def normalize_dashboard_path(path: str | None, *, default: str = "/dashboard/") -> str:
    """Normalize DASHBOARD_PATH to a leading+trailing-slash form."""
    raw = (path or "").strip().strip('"').strip("'")
    if not raw:
        return default
    if not raw.startswith("/"):
        raw = "/" + raw
    if not raw.endswith("/"):
        raw = raw + "/"
    # Collapse duplicate slashes without touching the leading one
    while "//" in raw:
        raw = raw.replace("//", "/")
    return raw or default


def resolve_dashboard_path(env_text: str | None = None) -> str:
    """Panel UI path from .env: DASHBOARD_PATH (PasarGuard/Marzban), else legacy ROOT_PATH.

    PasarGuard and Marzban both use DASHBOARD_PATH (default ``/dashboard/``).
    Older setups sometimes set UVICORN_ROOT_PATH as a prefix before /dashboard/.
    """
    text = env_text if env_text is not None else ""
    dash = read_env_var(text, "DASHBOARD_PATH") if text else None
    if dash and str(dash).strip():
        return normalize_dashboard_path(str(dash))
    root = (read_env_var(text, "UVICORN_ROOT_PATH") or "").strip().rstrip("/") if text else ""
    if root:
        return normalize_dashboard_path(f"{root}/dashboard/")
    return "/dashboard/"


def build_dashboard_url(
    host: str,
    port: str | int = "8000",
    *,
    https: bool = True,
    root_path: str = "",
    dashboard_path: str | None = None,
) -> str:
    """Canonical panel login URL from host/port + DASHBOARD_PATH.

    Prefer ``dashboard_path`` (from DASHBOARD_PATH in .env). Legacy callers may
    still pass ``root_path`` (UVICORN_ROOT_PATH) which prefixes ``/dashboard/``.
    """
    host = (host or "").strip()
    port = str(port or "8000").strip() or "8000"
    if dashboard_path is not None and str(dashboard_path).strip():
        path = normalize_dashboard_path(dashboard_path)
    elif root_path and str(root_path).strip() and str(root_path).strip() != "/":
        path = normalize_dashboard_path(f"{str(root_path).rstrip('/')}/dashboard/")
    else:
        path = "/dashboard/"
    scheme = "https" if https else "http"
    return f"{scheme}://{host}:{port}{path}"


def get_panel_access_info(prefer_host: str | None = None) -> dict:
    """Return login URL + categorized access guide for installed PasarGuard."""
    installed = is_pasarguard_installed()
    env_text = _read_env() if installed else ""
    detected_ip = _server_ip()
    port = (read_env_var(env_text, "UVICORN_PORT") if env_text else None) or "8000"
    root_path = (read_env_var(env_text, "UVICORN_ROOT_PATH") or "").rstrip("/")
    dashboard_path = resolve_dashboard_path(env_text) if env_text else "/dashboard/"
    ssl = _has_ssl(env_text) if env_text else False
    domain = _guess_domain(env_text) if env_text else None

    prefer = (prefer_host or "").strip() or None
    if prefer and _looks_like_ip(prefer):
        ip = prefer
        host = prefer
    elif prefer:
        domain = prefer
        ip = detected_ip
        host = prefer
    else:
        ip = detected_ip
        host = domain or ip

    public_https = build_dashboard_url(host, port, https=True, dashboard_path=dashboard_path)
    public_http = build_dashboard_url(host, port, https=False, dashboard_path=dashboard_path)
    localhost_url = build_dashboard_url("127.0.0.1", port, https=False, dashboard_path=dashboard_path)
    ssh_tunnel = f"ssh -L {port}:localhost:{port} user@{ip}"
    from app.config import PASARGUARD_DIR
    owner_cmd = "idontpanel cli generate-temp-key"
    env_path = str(PASARGUARD_DIR / ".env")
    backup_path = str(PASARGUARD_DIR / "backup") + "/"
    node_url = "https://github.com/PasarGuard/node"
    docs_url = "https://docs.pasarguard.org/en/panel/installation/"

    # Prefer the real externally reachable address. Without a certificate,
    # use HTTP explicitly (a domain name alone does not make HTTPS available).
    # Do not send operators to 127.0.0.1: that address points to their own
    # device when opened from a remote browser.
    login_url = public_https if ssl else public_http
    browser_url = login_url
    needs_tunnel = bool(not ssl and ip == "127.0.0.1")

    guide = {
        "en": [
            {
                "title": "1) Create owner account",
                "items": [
                    {"text": "On the server generate a one-time key:", "copy": owner_cmd},
                    {"text": "Open the panel → Owner access → Create owner → paste the key.", "copy": None},
                    {"text": "The key expires in about 5 minutes and works once.", "copy": None},
                ],
            },
            {
                "title": "2) Panel address",
                "items": [
                    {"text": "Dashboard URL:", "copy": login_url},
                    {"text": "Config file:", "copy": env_path},
                    {"text": "Change port/path with UVICORN_PORT and DASHBOARD_PATH in .env", "copy": None},
                ],
            },
            {
                "title": "3) HTTP access (no SSL)",
                "items": [
                    {"text": "This address uses unencrypted HTTP. Use HTTPS with a valid certificate for production.", "copy": None},
                    {"text": "If it does not open, allow the panel TCP port in the VPS/provider firewall and verify Docker publishes it on 0.0.0.0.", "copy": None},
                    {"text": "If the server is behind NAT, set PGP_PUBLIC_IP to its public IPv4 address.", "copy": None},
                ],
            } if not ssl else None,
            {
                "title": "4) Node (optional)",
                "items": [
                    {"text": "For master/proxy configs install a node:", "copy": node_url},
                    {"text": "Docs:", "copy": docs_url},
                ],
            },
        ],
        "fa": [
            {
                "title": "۱) ساخت حساب Owner",
                "items": [
                    {"text": "روی سرور این دستور را بزنید:", "copy": owner_cmd},
                    {"text": "پنل را باز کنید → Owner access → Create owner → کلید را وارد کنید.", "copy": None},
                    {"text": "کلید حدود ۵ دقیقه اعتبار دارد و یک‌بارمصرف است.", "copy": None},
                ],
            },
            {
                "title": "۲) آدرس پنل",
                "items": [
                    {"text": "لینک داشبورد:", "copy": login_url},
                    {"text": "مسیر فایل تنظیمات:", "copy": env_path},
                    {"text": "پورت و path را با UVICORN_PORT و DASHBOARD_PATH در .env عوض کنید.", "copy": None},
                ],
            },
            {
                "title": "۳) دسترسی HTTP (بدون SSL)",
                "items": [
                    {"text": "این آدرس از HTTP بدون رمزنگاری استفاده می‌کند؛ برای استفادهٔ دائمی، HTTPS معتبر فعال کنید.", "copy": None},
                    {"text": "اگر باز نشد، پورت TCP پنل را در فایروال VPS باز کنید و انتشار پورت Docker روی 0.0.0.0 را بررسی کنید.", "copy": None},
                    {"text": "اگر سرور پشت NAT است، متغیر PGP_PUBLIC_IP را با IPv4 عمومی تنظیم کنید.", "copy": None},
                ],
            } if not ssl else None,
            {
                "title": "۴) نود (اختیاری)",
                "items": [
                    {"text": "برای مستر کانفیگ به نود نیاز دارید:", "copy": node_url},
                    {"text": "مستندات نصب:", "copy": docs_url},
                ],
            },
        ],
        "ru": [
            {
                "title": "1) Создать Owner",
                "items": [
                    {"text": "На сервере выполните:", "copy": owner_cmd},
                    {"text": "Панель → Owner access → Create owner → вставьте ключ.", "copy": None},
                    {"text": "Ключ действует ~5 минут и одноразовый.", "copy": None},
                ],
            },
            {
                "title": "2) Адрес панели",
                "items": [
                    {"text": "URL дашборда:", "copy": login_url},
                    {"text": "Файл настроек:", "copy": env_path},
                    {"text": "Порт/path: UVICORN_PORT и DASHBOARD_PATH в .env", "copy": None},
                ],
            },
            {
                "title": "3) HTTP-доступ (без SSL)",
                "items": [
                    {"text": "Этот адрес использует незашифрованный HTTP. Для постоянного использования настройте HTTPS.", "copy": None},
                    {"text": "Если страница не открывается, разрешите TCP-порт панели в firewall VPS и проверьте публикацию Docker на 0.0.0.0.", "copy": None},
                    {"text": "Если сервер за NAT, задайте PGP_PUBLIC_IP с публичным IPv4.", "copy": None},
                ],
            } if not ssl else None,
            {
                "title": "4) Node (опционально)",
                "items": [
                    {"text": "Для master-конфигов нужна нода:", "copy": node_url},
                    {"text": "Документация:", "copy": docs_url},
                ],
            },
        ],
    }
    # Drop None sections (SSL case)
    for lang in guide:
        guide[lang] = [s for s in guide[lang] if s]

    # Legacy flat notes (compat)
    no_ssl_notes = {
        "en": [i["text"] + (f" {i['copy']}" if i.get("copy") else "") for s in guide["en"] if "SSL" in s["title"] or "SSH" in s["title"] for i in s["items"]],
        "fa": [i["text"] + (f" {i['copy']}" if i.get("copy") else "") for s in guide["fa"] if "SSL" in s["title"] or "SSH" in s["title"] for i in s["items"]],
        "ru": [i["text"] + (f" {i['copy']}" if i.get("copy") else "") for s in guide["ru"] if "SSL" in s["title"] or "SSH" in s["title"] for i in s["items"]],
    }
    owner_notes = {
        "en": [i["text"] + (f" {i['copy']}" if i.get("copy") else "") for s in guide["en"][:2] for i in s["items"]],
        "fa": [i["text"] + (f" {i['copy']}" if i.get("copy") else "") for s in guide["fa"][:2] for i in s["items"]],
        "ru": [i["text"] + (f" {i['copy']}" if i.get("copy") else "") for s in guide["ru"][:2] for i in s["items"]],
    }

    return {
        "installed": installed,
        "ssl": ssl,
        "domain": domain,
        "host": host,
        "ip": ip,
        "port": port,
        "root_path": root_path or "/",
        "dashboard_path": dashboard_path,
        "panel_url": login_url,
        "browser_url": browser_url,
        "requires_ssh_tunnel": needs_tunnel,
        "public_url": login_url,
        "public_http_url": public_http,
        "localhost_url": localhost_url,
        "login_url": login_url,
        "ssh_tunnel": ssh_tunnel,
        "owner_cmd": owner_cmd,
        "db_type": get_pasarguard_db_type() if installed else None,
        "env": public_env_summary(get_pasarguard_env_summary()) if installed else None,
        "guide": guide,
        "no_ssl_notes": no_ssl_notes,
        "owner_notes": owner_notes,
        "node_url": node_url,
        "docs_url": docs_url,
        "env_path": env_path,
        "backup_path": backup_path,
    }

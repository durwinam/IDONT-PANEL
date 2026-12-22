"""Restore for ITP-Migrator-layout archives (db_dump/, db_backup.sql, pasarguard_data/, ...).

Runs as a detached process started by the panel API (or from the CLI):
    python -m app.embedded.itp_backup.restore_migrator <archive.zip> <app_dir> <data_dir>
Progress is written to <ITP_BACKUP_DIR>/restore-status.json.
"""
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

from .constants import BACKUP_DIR, CONTAINER_DATA_DIR
from .database import wait_db, wrap_db_cmd
from .panel import detect_backend, read_env
from .restore import extract_prefix, safe_target
from .shell import compose, compose_base, run

STATUS_FILE = os.path.join(BACKUP_DIR, "restore-status.json")
SPECIAL = ("db_dump/", "pasarguard_data/", "pg_node_opt/", "pg_node_data/", "external_files/")
# Layout aliases accepted by ITP-Migrator >= 1.5.20
DB_DIRS = ("db_dump", "pg_dump")
DATA_DIRS = ("pasarguard_data", "var/lib/pasarguard")
# Destination-owned .env settings: never overwritten by the source backup (migrator 1.5.17-1.5.19).
KEEP_DEST_PREFIX = ("DB_", "POSTGRES_", "MYSQL_", "MARIADB_", "TIMESCALE", "IDONTPANEL_", "IDONT_")
KEEP_DEST_KEYS = {"SQLALCHEMY_DATABASE_URL"}
# The panel address always follows the backup: when the backup does not set one
# of these, the destination value is dropped instead of being carried over.
ADDRESS_KEYS = {
    "UVICORN_PORT", "UVICORN_UDS", "UVICORN_ROOT_PATH", "DASHBOARD_PATH",
    "UVICORN_SSL_CERTFILE", "UVICORN_SSL_KEYFILE", "UVICORN_SSL_CA_TYPE",
    "SUBSCRIPTION_PATH", "XRAY_SUBSCRIPTION_PATH", "SUBSCRIPTION_URL_PREFIX",
    "XRAY_SUBSCRIPTION_URL_PREFIX", "IDONTPANEL_SUBSCRIPTION_PORT",
}
COMPOSE_NAMES = {"docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"}


def _first_prefix(names, candidates):
    for c in candidates:
        if any(n.startswith(c + "/") for n in names):
            return c
    return None


def _strip_prefix(name, prefix):
    return name[len(prefix) + 1:] if prefix and name.startswith(prefix + "/") else None


def set_status(state, message, **extra):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    tmp = STATUS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"state": state, "message": message, "ts": int(time.time()), **extra}, f)
    os.replace(tmp, STATUS_FILE)


def detect_layout(names):
    if "manifest.json" in names:
        return "legacy"
    if (_first_prefix(names, DB_DIRS + DATA_DIRS) or "db_backup.sql" in names):
        return "migrator"
    return None


MIGRATIONS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "db", "migrations", "versions")


def _known_revisions():
    revs = set()
    for name in os.listdir(MIGRATIONS_DIR):
        if name.endswith(".py"):
            with open(os.path.join(MIGRATIONS_DIR, name), encoding="utf-8", errors="replace") as f:
                m = re.search(r"(?m)^revision[^=\n]*=\s*[\"'](\w+)", f.read())
            if m:
                revs.add(m.group(1))
    return revs


def _dump_revision(zf, names):
    """Alembic revision stored in a MySQL or PostgreSQL SQL dump, or None."""
    for member in ("db_backup.sql",) + tuple(f"{d}/db-001.sql" for d in DB_DIRS):
        if member not in names:
            continue
        in_copy = False
        with zf.open(member) as f:
            for line in f:
                if in_copy:
                    return line.decode(errors="replace").strip()
                if line.startswith(b"INSERT INTO `alembic_version`"):
                    m = re.search(rb"\('(\w+)'\)", line)
                    return m.group(1).decode() if m else None
                in_copy = line.startswith(b"COPY public.alembic_version ")
    return None


def validate_archive(path):
    """Cheap, safe pre-checks. Returns the layout name or raises ValueError."""
    if not zipfile.is_zipfile(path):
        raise ValueError("The uploaded file is not a valid ZIP archive")
    with zipfile.ZipFile(path) as zf:
        bad = zf.testzip()
        if bad:
            raise ValueError(f"Archive is corrupted ({bad})")
        names = zf.namelist()
        for n in names:
            if n.startswith("/") or ".." in n.split("/"):
                raise ValueError("Archive contains unsafe paths")
        layout = detect_layout(names)
        if not layout:
            raise ValueError("Not an ITP-Backup / ITP-Migrator panel archive")
        rev = _dump_revision(zf, set(names))
        if rev and rev not in _known_revisions():
            # Loading it here would leave a database the panel cannot start on.
            raise ValueError(
                f"This backup comes from another panel (database revision {rev}), for example PasarGuard. "
                "Import it with ITP-Migrator instead. Nothing was changed."
            )
        has_db = "manifest.json" in names or any(
            n == "db_backup.sql"
            or n in tuple(f"{d}/db-001.sql" for d in DB_DIRS)
            or (n.startswith(tuple(d + "/" for d in DATA_DIRS)) and n.endswith((".sqlite3", ".sqlite", ".db")))
            for n in names
        )
        if not has_db:
            raise ValueError("The backup contains no database. Nothing was changed.")
        return layout


def _extract_file(zf, zi, dest_root):
    t = safe_target(dest_root, zi.filename)
    os.makedirs(os.path.dirname(t), exist_ok=True)
    with zf.open(zi) as s, open(t, "wb") as d:
        shutil.copyfileobj(s, d)
    mode = (zi.external_attr >> 16) & 0o777
    if mode:
        os.chmod(t, mode)


def _pipe_file_to_cmd(path, cmd, env, cwd):
    with open(path, "rb") as f:
        p = subprocess.run(cmd, env=env, cwd=cwd, stdin=f, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.returncode, p.stdout.decode(errors="replace"), p.stderr.decode(errors="replace")


def _sanitize_sql(src, dst, user):
    """Drop statements that would redirect the load or change destination roles/credentials."""
    u = re.escape(user or "\0")
    bad = re.compile(
        rb"^(\\connect\b|(CREATE|DROP|ALTER) DATABASE\b|(CREATE|DROP) ROLE (IF EXISTS )?\"?(postgres)\"?\b"
        rb"|ALTER ROLE \"?(postgres|" + u.encode() + rb")\"?\b|(CREATE|DROP) ROLE (IF EXISTS )?\"?" + u.encode() + rb"\"?\b)",
        re.I,
    )
    with open(src, "rb") as f, open(dst, "wb") as o:
        for line in f:
            if not bad.match(line):
                o.write(line)


def _merge_env(src_bytes, dest_env, dest_text):
    """Source .env values win, except destination-owned DB/bind keys; destination-only keys are kept."""
    lines, seen = [], set()
    for raw in src_bytes.decode(errors="replace").splitlines():
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", raw)
        k = m.group(1) if m else None
        if k and k in dest_env and k not in ADDRESS_KEYS and (k in KEEP_DEST_KEYS or k.startswith(KEEP_DEST_PREFIX)):
            raw = _dest_line(dest_text, k) or raw
        if k:
            seen.add(k)
        lines.append(raw)
    extra = [_dest_line(dest_text, k) for k in dest_env if k not in seen and k not in ADDRESS_KEYS]
    extra = [x for x in extra if x]
    if extra:
        lines += ["", "# kept from the destination installation"] + extra
    # The panel always listens on every interface. Without TLS it would fall
    # back to localhost unless insecure HTTP is explicitly allowed.
    lines = [x for x in lines if not re.match(r"^\s*UVICORN_HOST\s*=", x)] + ['UVICORN_HOST="0.0.0.0"']
    has_tls = all(
        any(re.match(r"^\s*" + k + r"\s*=\s*[\"']?[^\s\"']", x) for x in lines)
        for k in ("UVICORN_SSL_CERTFILE", "UVICORN_SSL_KEYFILE")
    )
    if not has_tls:
        lines = [x for x in lines if not re.match(r"^\s*PASARGUARD_ALLOW_INSECURE_HTTP\s*=", x)]
        lines.append("PASARGUARD_ALLOW_INSECURE_HTTP=true")
    return ("\n".join(lines) + "\n").encode()


def _dest_line(text, key):
    for raw in text.splitlines():
        if re.match(r"^\s*" + re.escape(key) + r"\s*=", raw):
            return raw
    return None


def _fix_ssl_paths(app_dir, data_dir):
    """Point UVICORN_SSL_* at a file that exists; fall back to <data>/certs/<basename>."""
    path = os.path.join(app_dir, ".env")
    if not (data_dir and os.path.isfile(path)):
        return
    text = open(path, errors="replace").read()
    env, changed = read_env(path), False
    for key in ("UVICORN_SSL_CERTFILE", "UVICORN_SSL_KEYFILE"):
        val = env.get(key)
        if not val:
            continue
        host = os.path.join(data_dir, val[len(CONTAINER_DATA_DIR) + 1:]) if val.startswith(CONTAINER_DATA_DIR + "/") else val
        if os.path.isfile(host):
            continue
        cand = os.path.join(data_dir, "certs", os.path.basename(val))
        if os.path.isfile(cand):
            new = f"{CONTAINER_DATA_DIR}/certs/{os.path.basename(val)}"
            text = re.sub(r"(?m)^(\s*" + key + r"\s*=).*$", lambda m: m.group(1) + new, text)
            changed = True
    if changed:
        with open(path, "w") as f:
            f.write(text)


def _restore_db(app_dir, data_dir, tmp_root, zf, names):
    db, flavor, svc, _ = detect_backend(app_dir)
    if db["scheme"] == "sqlite":
        # The SQLite file travels inside pasarguard_data/; drop stale journals.
        for dp, _, fns in os.walk(data_dir or ""):
            for fn in fns:
                if fn.endswith(("-wal", "-shm", "-journal")):
                    with contextlib.suppress(OSError):
                        os.remove(os.path.join(dp, fn))
        return "SQLite database restored with the data directory"
    if svc and compose_base():
        rc, _, e = compose(app_dir, "up", "-d", svc)
        if rc != 0:
            raise RuntimeError(f"Could not start database service: {e.strip()[-300:]}")
    if not wait_db(app_dir, svc, db, flavor):
        raise RuntimeError("Database did not become ready")

    if db["scheme"] == "postgresql":
        dbdir = _first_prefix(names, DB_DIRS)
        if not dbdir or f"{dbdir}/db-001.sql" not in names:
            raise RuntimeError("db_dump/db-001.sql is missing from the archive")
        extract_prefix(zf, dbdir, os.path.join(tmp_root, "db_dump"))
        hf = ["-h", db["host"] or "127.0.0.1", "-p", str(db["port"] or 5432)]
        pw = {"PGPASSWORD": db["password"] or ""}

        def psql(dbname, sql=None, file=None):
            argv = ["psql", "-U", db["user"], "-d", dbname, "-v", "ON_ERROR_STOP=0"] + (["-c", sql] if sql else [])
            cmd, env, cwd = wrap_db_cmd(app_dir, svc, db, argv, pw, hf)
            return _pipe_file_to_cmd(file, cmd, env, cwd) if file else run(cmd, env=env, cwd=cwd)

        d = os.path.join(tmp_root, "db_dump")
        gl, main_sql = os.path.join(d, "globals.sql"), os.path.join(d, "db-001.sql")
        if os.path.isfile(gl) and os.path.getsize(gl):
            _sanitize_sql(gl, gl + ".clean", db["user"])
            psql("postgres", file=gl + ".clean")
        _sanitize_sql(main_sql, main_sql + ".clean", db["user"])
        psql("postgres", f'CREATE DATABASE "{db["name"]}"')  # ignored if it exists
        ts = flavor == "timescaledb"
        if ts:
            psql(db["name"], "CREATE EXTENSION IF NOT EXISTS timescaledb")
            psql(db["name"], "SELECT timescaledb_pre_restore()")
        rc, _, e = psql(db["name"], file=main_sql + ".clean")
        if ts:
            psql(db["name"], "SELECT timescaledb_post_restore()")
        if rc != 0:
            raise RuntimeError(f"PostgreSQL restore failed: {e.strip()[-300:]}")
        errs = e.count("ERROR")
        return "PostgreSQL restored" + (f" ({errs} non-fatal errors)" if errs else "")

    if "db_backup.sql" not in names:
        raise RuntimeError("db_backup.sql is missing from the archive")
    sql = os.path.join(tmp_root, "db_backup.sql")
    _extract_file(zf, zf.getinfo("db_backup.sql"), tmp_root)
    last = ""
    for b in ("mysql", "mariadb"):
        cmd, env, cwd = wrap_db_cmd(app_dir, svc, db, [b, "-u", db["user"]], {"MYSQL_PWD": db["password"] or ""},
                                    ["-h", db["host"] or "127.0.0.1", "-P", str(db["port"] or 3306)])
        rc, _, e = _pipe_file_to_cmd(sql, cmd, env, cwd)
        if rc == 0:
            return "MySQL/MariaDB restored"
        last = e.strip()[-300:]
    raise RuntimeError(f"MySQL restore failed: {last}")


def restore_migrator(archive, app_dir, data_dir):
    tmp_root = tempfile.mkdtemp(prefix="itp-restore-")
    try:
        layout = validate_archive(archive)
        if layout == "legacy":
            from .restore import do_restore
            set_status("running", "Restoring ITP-Backup archive ...")
            do_restore(archive, assume_yes=True, skip_safety=False)
            set_status("done", "Restore finished (legacy layout)")
            return
        set_status("running", "Creating a safety backup of the current state ...")
        try:
            from .archive import create_archive
            from .constants import DEFAULTS
            cfg = dict(DEFAULTS)
            cfg.update({"title": "IDONT-PANEL", "app_dir": app_dir, "data_dir": data_dir or "",
                        "layout": "migrator", "send_telegram": False})
            create_archive(cfg, "pre-restore")
        except Exception as exc:  # never restore without a way back
            raise RuntimeError(f"Safety backup failed, restore aborted: {str(exc)[:200]}") from exc

        with zipfile.ZipFile(archive) as zf:
            names = set(zf.namelist())
            set_status("running", "Restoring configuration and data files ...")
            ext_map = {}
            if "external_files.json" in names:
                with contextlib.suppress(Exception):
                    ext_map = json.loads(zf.read("external_files.json"))
            for zi in zf.infolist():
                n = zi.filename
                if zi.is_dir() or n == "external_files.json" or n.startswith(tuple(d + "/" for d in DB_DIRS) + ("pg_node_",)) or n == "db_backup.sql":
                    continue
                dpre = _first_prefix([n], DATA_DIRS)
                if dpre:
                    if data_dir:
                        t = safe_target(os.path.abspath(data_dir), _strip_prefix(n, dpre))
                        os.makedirs(os.path.dirname(t), exist_ok=True)
                        with zf.open(zi) as s, open(t, "wb") as d:
                            shutil.copyfileobj(s, d)
                        mode = (zi.external_attr >> 16) & 0o777
                        mode and os.chmod(t, mode)
                elif n.startswith("external_files/"):
                    target = ext_map.get(n)
                    if target and os.path.isabs(target):
                        os.makedirs(os.path.dirname(target), exist_ok=True)
                        with zf.open(zi) as s, open(target, "wb") as d:
                            shutil.copyfileobj(s, d)
                elif n in COMPOSE_NAMES:
                    continue  # keep the destination docker-compose.yml (ports, volumes, DB service)
                elif n == ".env":
                    envp = os.path.join(os.path.abspath(app_dir), ".env")
                    dtext = open(envp, errors="replace").read() if os.path.isfile(envp) else ""
                    merged = _merge_env(zf.read(zi), read_env(envp), dtext)
                    with open(envp, "wb") as out:
                        out.write(merged)
                    os.chmod(envp, 0o600)
                else:
                    _extract_file(zf, zi, os.path.abspath(app_dir))
            _fix_ssl_paths(os.path.abspath(app_dir), data_dir)
            set_status("running", "Restoring the database ...")
            msg = _restore_db(app_dir, data_dir, tmp_root, zf, names)
        set_status("running", f"{msg}. Restarting the panel ...")
        if compose_base():
            rc, _, e = compose(app_dir, "up", "-d", "--force-recreate", timeout=900)
            if rc != 0:
                raise RuntimeError(f"{msg}, but the panel restart failed: {e.strip()[-250:]}")
            set_status("done", f"{msg}. Panel restarted.")
        else:
            # Inside the panel container there is no docker CLI.
            set_status("done", f"{msg}. Now run on the server: cd /opt/idontpanel && docker compose up -d --force-recreate")
    except Exception as exc:
        set_status("failed", str(exc)[:400])
        if compose_base():
            with contextlib.suppress(Exception):
                compose(app_dir, "up", "-d")  # do not leave the panel stopped
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("usage: restore_migrator <archive.zip> <app_dir> [data_dir]")
    restore_migrator(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")

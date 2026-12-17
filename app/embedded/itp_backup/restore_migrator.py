"""Restore for ITP-Migrator-layout archives (db_dump/, db_backup.sql, pasarguard_data/, ...).

Runs as a detached process started by the panel API (or from the CLI):
    python -m app.embedded.itp_backup.restore_migrator <archive.zip> <app_dir> <data_dir>
Progress is written to <ITP_BACKUP_DIR>/restore-status.json.
"""
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

from .constants import BACKUP_DIR
from .database import wait_db, wrap_db_cmd
from .panel import detect_backend
from .restore import extract_prefix, safe_target
from .shell import compose, compose_base, run

STATUS_FILE = os.path.join(BACKUP_DIR, "restore-status.json")
SPECIAL = ("db_dump/", "pasarguard_data/", "pg_node_opt/", "pg_node_data/", "external_files/")


def set_status(state, message, **extra):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    tmp = STATUS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"state": state, "message": message, "ts": int(time.time()), **extra}, f)
    os.replace(tmp, STATUS_FILE)


def detect_layout(names):
    if "manifest.json" in names:
        return "legacy"
    if any(n.startswith("db_dump/") or n == "db_backup.sql" or n.startswith("pasarguard_data/") for n in names):
        return "migrator"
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
        if "db_dump/db-001.sql" not in names:
            raise RuntimeError("db_dump/db-001.sql is missing from the archive")
        extract_prefix(zf, "db_dump", os.path.join(tmp_root, "db_dump"))
        hf = ["-h", db["host"] or "127.0.0.1", "-p", str(db["port"] or 5432)]
        pw = {"PGPASSWORD": db["password"] or ""}

        def psql(dbname, sql=None, file=None):
            argv = ["psql", "-U", db["user"], "-d", dbname, "-v", "ON_ERROR_STOP=0"] + (["-c", sql] if sql else [])
            cmd, env, cwd = wrap_db_cmd(app_dir, svc, db, argv, pw, hf)
            return _pipe_file_to_cmd(file, cmd, env, cwd) if file else run(cmd, env=env, cwd=cwd)

        d = os.path.join(tmp_root, "db_dump")
        psql("postgres", file=os.path.join(d, "globals.sql")) if os.path.getsize(os.path.join(d, "globals.sql")) else None
        psql("postgres", f'CREATE DATABASE "{db["name"]}"')  # ignored if it exists
        ts = flavor == "timescaledb"
        if ts:
            psql(db["name"], "CREATE EXTENSION IF NOT EXISTS timescaledb")
            psql(db["name"], "SELECT timescaledb_pre_restore()")
        rc, _, e = psql(db["name"], file=os.path.join(d, "db-001.sql"))
        if ts:
            psql(db["name"], "SELECT timescaledb_post_restore()")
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
                if zi.is_dir() or n == "external_files.json" or n.startswith(("db_dump/", "pg_node_")) or n == "db_backup.sql":
                    continue
                if n.startswith("pasarguard_data/"):
                    if data_dir:
                        t = safe_target(os.path.abspath(data_dir), n[len("pasarguard_data/"):])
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
                else:
                    _extract_file(zf, zi, os.path.abspath(app_dir))
            set_status("running", "Restoring the database ...")
            msg = _restore_db(app_dir, data_dir, tmp_root, zf, names)
        set_status("running", f"{msg}. Restarting the panel ...")
        if compose_base():
            compose(app_dir, "up", "-d", "--force-recreate", timeout=900)
        set_status("done", f"{msg}. Panel restarted.")
    except Exception as exc:
        set_status("failed", str(exc)[:400])
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("usage: restore_migrator <archive.zip> <app_dir> [data_dir]")
    restore_migrator(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")

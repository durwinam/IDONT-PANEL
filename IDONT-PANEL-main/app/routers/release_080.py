"""Lightweight owner/admin APIs introduced for the 0.8.0 feature rollout.

Network probes are bounded and non-blocking; this router intentionally does not
start recurring work in the request process.
"""
from __future__ import annotations

import logging

import asyncio
import contextlib
import csv
import io
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import time
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text

from app.db import AsyncSession, get_db
from app.db.models import Node, Admin, AdminAuditLog, AdminHostPreference, ProxyHost, User, InboundCoefficient
from app.models.admin import AdminDetails
from app.subscription.factor import format_factor, load_factors, reset_factor_cache
from app.routers.authentication import get_current, require_owner, require_permission
from app.nats import is_nats_enabled
from app.nats.node_rpc import node_nats_client
from app.nats.scheduler_rpc import scheduler_nats_client

router = APIRouter(tags=["Release 0.8.0"], prefix="/api")
PROBE_TIMEOUT = 10.0
# Concurrent runs would delete each other's *.partial files (per worker process).
_backup_lock = asyncio.Lock()


async def _connect(host: str, port: int, *, tls: bool = False, server_name: str | None = None) -> dict[str, Any]:
    started = time.perf_counter()
    writer = None
    try:
        ssl_context = ssl.create_default_context() if tls else None
        async with asyncio.timeout(PROBE_TIMEOUT):
            _reader, writer = await asyncio.open_connection(
                host, port, ssl=ssl_context,
                server_hostname=(server_name or host) if tls else None,
                ssl_handshake_timeout=PROBE_TIMEOUT if tls else None,
            )
        return {"status": "ok", "latency_ms": round((time.perf_counter() - started) * 1000, 2)}
    except TimeoutError:
        return {"status": "timeout", "latency_ms": None}
    except (OSError, ssl.SSLError, ValueError) as exc:
        return {"status": "error", "latency_ms": None, "error": str(exc)[:180]}
    finally:
        if writer is not None:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass


async def _icmp(host: str) -> dict[str, Any]:
    """Five ICMP attempts, bounded to ten seconds; no shell invocation."""
    # A leading dash would be parsed by ping as an option.
    if host.startswith("-"):
        return {"status": "invalid", "error": "Invalid address", "packet_loss_percent": None}
    proc = None
    try:
        proc = await asyncio.create_subprocess_exec(
            "ping", "-n", "-c", "5", "-W", "2", host,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        async with asyncio.timeout(PROBE_TIMEOUT):
            out, err = await proc.communicate()
        received = None
        avg_rtt = None
        for line in out.decode("utf-8", "replace").splitlines():
            if "packets transmitted" in line and "received" in line:
                try:
                    received = int(line.split(",")[1].strip().split()[0])
                except (ValueError, IndexError):
                    pass
            elif line.startswith(("rtt ", "round-trip ")) and "=" in line:
                # "rtt min/avg/max/mdev = 1.2/3.4/5.6/0.7 ms"
                try:
                    avg_rtt = round(float(line.split("=")[1].strip().split("/")[1]), 2)
                except (ValueError, IndexError):
                    pass
        if received is None:
            # ping never ran a test (DNS failure, missing privileges, ...).
            return {"status": "error", "error": err.decode("utf-8", "replace").strip()[:180],
                    "packet_loss_percent": None}
        return {"status": "ok" if received else "timeout", "latency_ms": avg_rtt,
                "sent": 5, "received": received, "packet_loss_percent": round((5-received)*20, 1)}
    except FileNotFoundError:
        return {"status": "unavailable", "error": "ping utility is not installed", "packet_loss_percent": None}
    except TimeoutError:
        return {"status": "timeout", "packet_loss_percent": 100.0}
    except (OSError, ValueError) as exc:
        return {"status": "error", "error": str(exc)[:180], "packet_loss_percent": None}
    finally:
        # Also covers client disconnects (cancellation), not only timeouts.
        if proc is not None and proc.returncode is None:
            proc.kill()
            await proc.wait()


@router.get("/system/health/detailed")
async def detailed_system_health(
    db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(require_permission("system", "read"))
):
    """Cheap readiness snapshot; expensive diagnostics are deliberately excluded."""
    checks: dict[str, Any] = {}
    started = time.perf_counter()
    try:
        await asyncio.wait_for(db.execute(text("SELECT 1")), timeout=2.0)
        checks["database"] = {"status": "ok", "latency_ms": round((time.perf_counter()-started)*1000, 2)}
    except Exception as exc:
        checks["database"] = {"status": "down", "error": str(exc)[:160]}
    try:
        import psutil
        checks["process"] = {"status": "ok", "cpu_percent": psutil.cpu_percent(interval=None),
                             "memory_percent": psutil.Process().memory_percent()}
    except Exception:
        checks["process"] = {"status": "unknown"}
    checks["api"] = {"status": "ok"}
    return {"checked_at": datetime.now(UTC).isoformat(), "checks": checks}


@router.get("/system/nodes-health")
async def live_nodes_health(
    db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(require_permission("system", "read"))
):
    """Live reachability of every Node (TCP to its service port) combined with its reported core state."""
    rows = (await db.execute(select(Node.id, Node.name, Node.address, Node.port, Node.status, Node.message).order_by(Node.id))).all()
    limit = asyncio.Semaphore(20)

    async def probe(row) -> dict[str, Any]:
        state = getattr(row.status, "value", row.status)
        item = {"id": row.id, "name": row.name, "status": state, "latency_ms": None,
                "health": state, "message": (row.message or "")[:200]}
        if state in ("disabled", "limited"):
            return item
        async with limit:
            started = time.perf_counter()
            try:
                _, writer = await asyncio.wait_for(asyncio.open_connection(row.address, row.port), timeout=3.0)
            except Exception as exc:
                item.update(health="down", message=item["message"] or type(exc).__name__)
                return item
            item["latency_ms"] = round((time.perf_counter() - started) * 1000)
            writer.close()
        item["health"] = {"connected": "healthy", "connecting": "connecting"}.get(state, "core_error")
        return item

    return {"checked_at": datetime.now(UTC).isoformat(), "nodes": await asyncio.gather(*(probe(row) for row in rows))}


async def _diagnostic_worker_probe(client: Any, action: str = "health_check") -> dict[str, Any]:
    """Probe a worker with a strict timeout; never block the request worker."""
    if not is_nats_enabled():
        return {"status": "disabled", "latency_ms": None}
    started = time.perf_counter()
    try:
        await asyncio.wait_for(client.request(action, {}, 3.0), timeout=3.5)
        return {"status": "ok", "latency_ms": round((time.perf_counter() - started) * 1000, 2)}
    except Exception as exc:
        return {"status": "down", "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                "error": type(exc).__name__}


async def _service_state(service: str) -> dict[str, Any]:
    """Read service state without shell interpolation or unbounded subprocesses."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "systemctl", "is-active", service,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            async with asyncio.timeout(2.0):
                stdout, _ = await proc.communicate()
        except TimeoutError:
            proc.kill()
            await proc.wait()
            return {"status": "unknown", "detail": "systemctl timed out"}
        state = stdout.decode("utf-8", "replace").strip()
        if proc.returncode == 0 and state == "active":
            return {"status": "ok", "detail": "active"}
        if state in {"inactive", "failed", "activating", "deactivating"}:
            return {"status": "warning", "detail": state}
        return {"status": "unknown", "detail": state or "service not found"}
    except FileNotFoundError:
        return {"status": "unknown", "detail": "systemctl unavailable"}
    except Exception as exc:
        return {"status": "unknown", "detail": type(exc).__name__}


@router.get("/system/diagnostics")
async def smart_diagnostics(
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("system", "read")),
):
    """On-demand diagnostic snapshot with bounded probes and actionable findings."""
    checks: dict[str, Any] = {}
    started = time.perf_counter()

    async def database_probe():
        t0 = time.perf_counter()
        try:
            await asyncio.wait_for(db.execute(text("SELECT 1")), timeout=2.0)
            return {"status": "ok", "latency_ms": round((time.perf_counter()-t0)*1000, 2)}
        except Exception as exc:
            return {"status": "down", "error": type(exc).__name__}

    async def local_services():
        return await asyncio.gather(_service_state("xray"), _service_state("neoexit"))

    db_task = asyncio.create_task(database_probe())
    worker_tasks = asyncio.gather(
        _diagnostic_worker_probe(node_nats_client),
        _diagnostic_worker_probe(scheduler_nats_client),
    )
    service_task = asyncio.create_task(local_services())
    checks["database"] = await db_task
    node_worker, scheduler_worker = await worker_tasks
    checks["node_worker"] = node_worker
    checks["scheduler_worker"] = scheduler_worker
    xray, neoexit = await service_task
    checks["xray_service"] = xray
    checks["neoexit_service"] = neoexit

    try:
        import psutil
        memory = psutil.virtual_memory()
        disk = shutil.disk_usage("/")
        checks["resources"] = {
            "status": "warning" if memory.percent >= 90 or disk.used / max(disk.total, 1) >= .90 else "ok",
            "cpu_percent": psutil.cpu_percent(interval=None),
            "memory_percent": round(memory.percent, 1),
            "disk_percent": round(disk.used / max(disk.total, 1) * 100, 1),
            "disk_free_bytes": int(disk.free),
        }
    except Exception as exc:
        checks["resources"] = {"status": "unknown", "error": type(exc).__name__}

    findings: list[dict[str, str]] = []
    for key, title, action in (
        ("database", "Database is unavailable", "Check database container/service logs and connection settings."),
        ("node_worker", "Node worker is unreachable", "Check NATS connectivity and the Node worker process."),
        ("scheduler_worker", "Scheduler worker is unreachable", "Check NATS connectivity and the scheduler worker process."),
        ("xray_service", "Xray service is not active", "Verify the Core configuration and inspect the Xray service logs."),
        ("neoexit_service", "NeoExit service is not active", "If NeoExit is configured, inspect its service and local SOCKS listener."),
    ):
        status = checks[key]["status"]
        if status in {"down", "warning"}:
            findings.append({"severity": "critical" if status == "down" and key == "database" else "warning",
                             "title": title, "recommendation": action, "check": key})
    resources = checks["resources"]
    if resources.get("status") == "warning":
        findings.append({"severity": "warning", "title": "Server resource pressure detected",
                         "recommendation": "Review memory and disk usage; remove only confirmed obsolete data and check workload growth.",
                         "check": "resources"})
    unknown_checks = [key for key, value in checks.items() if value.get("status") == "unknown"]
    if unknown_checks:
        findings.append({"severity": "info", "title": "Some checks could not be verified",
                         "recommendation": "Review the diagnostic details; an unknown result is not proof that the service is healthy or unhealthy.",
                         "check": ",".join(unknown_checks)})
    if not findings:
        findings.append({"severity": "success", "title": "No actionable issue detected",
                         "recommendation": "All enabled readiness checks passed. This is a snapshot, not a load or security audit.",
                         "check": "summary"})
    scored = [v["status"] for v in checks.values() if v.get("status") not in {"disabled", "unknown"}]
    score = round(sum(status == "ok" for status in scored) / max(len(scored), 1) * 100)
    return {"checked_at": datetime.now(UTC).isoformat(), "duration_ms": round((time.perf_counter()-started)*1000, 2),
            "health_score": score, "checks": checks, "findings": findings,
            "scope": "On-demand readiness diagnostics; does not change configuration or restart services."}


@router.get("/system/allocated-traffic")
async def allocated_traffic(
    db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(require_permission("users", "read"))
):
    """Aggregate configured quota and current usage, scoped to the requesting admin."""
    stmt = select(func.count(User.id), func.coalesce(func.sum(User.data_limit), 0),
                  func.coalesce(func.sum(User.used_traffic), 0))
    if not admin.is_owner:
        stmt = stmt.where(User.admin_id == admin.id)
    count, allocated, used = (await db.execute(stmt)).one()
    # Usage of unlimited users must not be subtracted from the allocated quota.
    limited_used = await db.scalar(stmt.with_only_columns(
        func.coalesce(func.sum(User.used_traffic), 0)).where(User.data_limit > 0))
    return {"users": int(count), "allocated_bytes": int(allocated), "used_bytes": int(used),
            "remaining_bytes": max(0, int(allocated)-int(limited_used)), "unlimited_users_excluded_from_quota": True}


@router.get("/system/allocated-traffic/admins")
async def allocated_traffic_by_admin(
    db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_owner)
):
    stmt = (select(Admin.id, Admin.username, func.count(User.id), func.coalesce(func.sum(User.data_limit), 0),
                   func.coalesce(func.sum(User.used_traffic), 0))
            .outerjoin(User, User.admin_id == Admin.id).group_by(Admin.id, Admin.username).order_by(Admin.username))
    rows = (await db.execute(stmt)).all()
    return [{"admin_id": int(r[0]), "admin": r[1], "users": int(r[2]), "allocated_bytes": int(r[3]),
             "used_bytes": int(r[4])} for r in rows]


@router.get("/users/export.csv")
async def export_users_csv(
    admin_id: int | None = Query(default=None), db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_owner), request: Request = None,
):
    stmt = select(User).order_by(User.id)
    if admin_id is not None:
        stmt = stmt.where(User.admin_id == admin_id)
    users = (await db.scalars(stmt)).all()
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["id", "username", "admin_id", "status", "data_limit_bytes", "used_traffic_bytes", "expire", "created_at"])
    for user in users:
        writer.writerow([user.id, user.username, user.admin_id, getattr(user.status, "value", user.status),
                         user.data_limit, user.used_traffic, user.expire.isoformat() if user.expire else "",
                         user.created_at.isoformat() if user.created_at else ""])
    db.add(AdminAuditLog(
        admin_id=admin.id, admin_username=admin.username, action="users.export_csv",
        resource_type="users", resource_id=str(admin_id) if admin_id is not None else "all",
        details={"row_count": len(users), "filter_admin_id": admin_id},
        ip_address=(request.client.host if request and request.client else "Unknown"),
        success=True,
    ))
    await db.commit()
    payload = "\ufeff" + output.getvalue()
    return StreamingResponse(iter([payload]), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="idont-users-{datetime.now(UTC):%Y%m%d-%H%M%S}.csv"'})


@router.post("/backup/download")
async def create_panel_backup(
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_owner),
):
    """Create an on-demand ITP-Backup-compatible archive and return it to the browser."""
    # Resolve the panel/data paths explicitly; never fall back to another product's directory.
    app_dir = os.environ.get("IDONT_PANEL_APP_DIR") or next(
        (p for p in ("/opt/idontpanel", "/opt/IDONT-PANEL", "/opt/idont-panel") if os.path.isdir(p)), None
    )
    if not app_dir:
        raise HTTPException(status_code=503, detail="Panel installation directory was not found")
    data_dir = os.environ.get("IDONT_PANEL_DATA_DIR") or next(
        (p for p in ("/var/lib/idontpanel", "/var/lib/idont-panel") if os.path.isdir(p)), None
    )
    backup_dir = os.environ.get("IDONT_PANEL_BACKUP_DIR", "/var/backups/idont-panel")

    # The embedded upstream constants read these variables at import time.
    os.environ["ITP_BACKUP_DIR"] = backup_dir
    from app.embedded.itp_backup.archive import create_archive, apply_retention
    from app.embedded.itp_backup.constants import DEFAULTS

    cfg = dict(DEFAULTS)
    cfg.update({"title": "IDONT-PANEL", "app_dir": app_dir, "data_dir": data_dir or "",
                "layout": "migrator", "send_telegram": False})
    try:
        async with _backup_lock:
            archive_path, manifest = await asyncio.to_thread(create_archive, cfg, "panel")
            await asyncio.to_thread(apply_retention, 5)
    except Exception as exc:
        db.add(AdminAuditLog(
            admin_id=admin.id, admin_username=admin.username, action="backup.create",
            resource_type="backup", details={"error": str(exc)[:240]},
            ip_address=(request.client.host if request.client else "Unknown"), success=False,
        ))
        await db.commit()
        raise HTTPException(status_code=500, detail=f"Backup failed: {str(exc)[:240]}") from exc

    db.add(AdminAuditLog(
        admin_id=admin.id, admin_username=admin.username, action="backup.create",
        resource_type="backup", resource_id=os.path.basename(archive_path),
        details={"bytes": os.path.getsize(archive_path), "files": manifest.get("files")},
        ip_address=(request.client.host if request.client else "Unknown"), success=True,
    ))
    await db.commit()
    return FileResponse(
        archive_path, media_type="application/zip", filename=os.path.basename(archive_path),
    )


def _panel_dirs() -> tuple[str | None, str, str]:
    app_dir = os.environ.get("IDONT_PANEL_APP_DIR") or next(
        (p for p in ("/opt/idontpanel", "/opt/IDONT-PANEL", "/opt/idont-panel") if os.path.isdir(p)), None
    )
    data_dir = os.environ.get("IDONT_PANEL_DATA_DIR") or next(
        (p for p in ("/var/lib/idontpanel", "/var/lib/idont-panel") if os.path.isdir(p)), ""
    )
    return app_dir, data_dir, os.environ.get("IDONT_PANEL_BACKUP_DIR", "/var/backups/idont-panel")


MAX_RESTORE_BYTES = 4 * 1024 ** 3


@router.post("/backup/restore")
async def restore_panel_backup(
    request: Request,
    file: UploadFile = File(...),
    confirm: str = Form(""),
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_owner),
):
    """Upload an ITP-Backup / ITP-Migrator archive and restore it in a detached process."""
    if confirm.strip() != "RESTORE":
        raise HTTPException(status_code=400, detail="Type RESTORE to confirm")
    app_dir, data_dir, backup_dir = _panel_dirs()
    if not app_dir:
        raise HTTPException(status_code=503, detail="Panel installation directory was not found")
    env_file = os.path.join(app_dir, ".env")
    if not os.access(app_dir, os.W_OK) or (os.path.exists(env_file) and not os.access(env_file, os.W_OK)):
        raise HTTPException(
            status_code=409,
            detail=(f"{app_dir} is mounted read-only inside the container, so the restore cannot write .env. "
                    "On the server: edit docker-compose.yml, change '<app_dir>:/opt/idontpanel:ro' to "
                    "'<app_dir>:/opt/idontpanel' (remove ':ro'), then run: docker compose up -d --force-recreate"),
        )
    os.environ["ITP_BACKUP_DIR"] = backup_dir
    from app.embedded.itp_backup import restore_migrator as rm

    status = os.path.join(backup_dir, "restore-status.json")
    if os.path.exists(status):
        with contextlib.suppress(Exception):
            cur = json.load(open(status))
            if cur.get("state") == "running" and time.time() - cur.get("ts", 0) < 1800:
                raise HTTPException(status_code=409, detail="A restore is already running")
    if _backup_lock.locked():
        raise HTTPException(status_code=409, detail="A backup is running; try again shortly")
    up_dir = os.path.join(backup_dir, "uploads")
    os.makedirs(up_dir, mode=0o700, exist_ok=True)
    dest = os.path.join(up_dir, f"restore-{int(time.time())}.zip")
    size = 0
    try:
        with open(dest, "wb") as out:
            while chunk := await file.read(1 << 20):
                size += len(chunk)
                if size > MAX_RESTORE_BYTES:
                    raise HTTPException(status_code=413, detail="Archive is too large")
                out.write(chunk)
        os.chmod(dest, 0o600)
        layout = await asyncio.to_thread(rm.validate_archive, dest)
    except ValueError as exc:
        os.path.exists(dest) and os.remove(dest)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        os.path.exists(dest) and os.remove(dest)
        raise
    db.add(AdminAuditLog(
        admin_id=admin.id, admin_username=admin.username, action="backup.restore",
        resource_type="backup", resource_id=(file.filename or "")[:120],
        details={"bytes": size, "layout": layout},
        ip_address=(request.client.host if request.client else "Unknown"), success=True,
    ))
    await db.commit()
    os.makedirs(backup_dir, exist_ok=True)
    with open(status, "w") as sf:
        json.dump({"state": "running", "message": "Restore started", "ts": int(time.time()), "layout": layout}, sf)
    env = dict(os.environ, ITP_BACKUP_DIR=backup_dir, ITP_ALLOW_NONROOT="1")
    subprocess.Popen(
        [sys.executable, "-m", "app.embedded.itp_backup.restore_migrator", dest, app_dir, data_dir],
        env=env, cwd=os.getcwd(), start_new_session=True,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return {"state": "running", "layout": layout}


@router.get("/backup/restore/status")
async def restore_status(admin: AdminDetails = Depends(require_owner)):
    _, _, backup_dir = _panel_dirs()
    try:
        with open(os.path.join(backup_dir, "restore-status.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"state": "idle", "message": ""}


@router.get("/audit-log")
async def get_audit_log(
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("system", "read")),
    start: datetime | None = Query(default=None),
    end: datetime | None = Query(default=None),
    action: str | None = Query(default=None, max_length=96),
    actor: str | None = Query(default=None, max_length=34),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
):
    """Return a paginated, filterable audit history scoped to the signed-in admin."""
    conditions = [AdminAuditLog.admin_id == admin.id]
    if start is not None:
        conditions.append(AdminAuditLog.created_at >= start)
    if end is not None:
        conditions.append(AdminAuditLog.created_at <= end)
    if action:
        conditions.append(AdminAuditLog.action.ilike(f"%{action.strip()}%"))
    if actor:
        conditions.append(AdminAuditLog.admin_username.ilike(f"%{actor.strip()}%"))
    base = select(AdminAuditLog).where(*conditions)
    total = int(await db.scalar(select(func.count()).select_from(base.subquery())) or 0)
    rows = (await db.scalars(
        base.order_by(AdminAuditLog.created_at.desc(), AdminAuditLog.id.desc())
        .offset(offset).limit(limit)
    )).all()
    return {
        "items": [{
            "id": row.id, "created_at": row.created_at.isoformat(),
            "admin": row.admin_username, "action": row.action,
            "resource_type": row.resource_type, "resource_id": row.resource_id,
            "details": row.details or {}, "ip_address": row.ip_address,
            "success": row.success,
        } for row in rows],
        "total": total, "offset": offset, "limit": limit,
    }


def _probe_targets(host: ProxyHost) -> list[str]:
    """Usable hostnames/IPs of a host: drops {VARIABLE} templates, wildcards, schemes and paths."""
    out: list[str] = []
    for raw in sorted(host.address or set()):
        a = str(raw).strip()
        a = re.sub(r"^[a-z][a-z0-9+.-]*://", "", a, flags=re.I).split("/")[0].split("?")[0]
        if a.startswith("[") and "]" in a:          # [ipv6] or [ipv6]:port
            a = a[1:a.index("]")]
        elif a.count(":") == 1:                    # host:port
            a = a.split(":")[0]
        a = a.removeprefix("*.").strip(".")
        if a and "{" not in a and "*" not in a and not a.startswith("-"):
            out.append(a)
    return out


@router.get("/host/health")
async def probe_all_hosts(
    db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(require_permission("hosts", "read")),
):
    """On-demand host probe. Each method has an independent 10s ceiling."""
    hosts = (await db.scalars(select(ProxyHost).where(ProxyHost.is_disabled.is_not(True)))).all()
    if not admin.is_owner:
        preferences = (await db.scalars(
            select(AdminHostPreference).where(AdminHostPreference.admin_id == admin.id)
        )).all()
        visibility = {item.host_id: item.is_assigned for item in preferences}
        hosts = [host for host in hosts if visibility.get(host.id, True)]
    semaphore = asyncio.Semaphore(12)
    async def probe(host: ProxyHost):
        targets = _probe_targets(host)
        port = int(host.port or 443)
        if not targets:
            return {"id": host.id, "remark": host.remark, "status": "invalid",
                    "error": "No concrete address (only {VARIABLE}/wildcard addresses)"}
        target = targets[0]
        async with semaphore:
            sni = [x for x in sorted(host.sni or set()) if "{" not in x and "*" not in x]
            icmp, tcp, tls = await asyncio.gather(
                _icmp(target),
                _connect(target, port),
                _connect(target, port, tls=True, server_name=sni[0] if sni else target),
            )
            # First address failed TCP -> try the remaining ones before reporting failure.
            for alt in targets[1:]:
                if tcp.get("status") == "ok":
                    break
                alt_tcp = await _connect(alt, port)
                if alt_tcp.get("status") == "ok":
                    target, tcp = alt, alt_tcp
                    icmp = await _icmp(alt)
                    tls = await _connect(alt, port, tls=True, server_name=sni[0] if sni else alt)
            return {"id": host.id, "remark": host.remark, "address": target, "port": port,
                    "icmp": icmp, "tcp": tcp, "tls": tls}
    results = await asyncio.gather(*(probe(h) for h in hosts))
    return {"checked_at": datetime.now(UTC).isoformat(), "count": len(results), "results": results,
            "note": "ICMP packet loss is measured from five probes; TLS measures TCP+TLS handshake time."}


class InboundCoefficientBody(BaseModel):
    inbound_tag: str = Field(min_length=1, max_length=256)
    usage_coefficient: float = Field(ge=0, le=1000, allow_inf_nan=False)
    data_limit: int | None = Field(default=None, ge=0, le=9_223_372_036_854_775_807)  # bytes; None keeps it
    reset_usage: bool = False


def _inbound_settings(tag: str, row: InboundCoefficient | None) -> dict:
    return {
        "inbound_tag": tag,
        "usage_coefficient": row.usage_coefficient if row else 1.0,
        "data_limit": row.data_limit if row else 0,
        "used_bytes": row.used_bytes if row else 0,
        "limit_reached": row.limit_reached if row else False,
    }


@router.get("/inbound-coefficient")
async def get_inbound_coefficient(
    inbound_tag: str = Query(min_length=1, max_length=256),
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_owner),
):
    row = await db.scalar(select(InboundCoefficient).where(InboundCoefficient.inbound_tag == inbound_tag))
    return _inbound_settings(inbound_tag, row)


@router.put("/inbound-coefficient")
async def set_inbound_coefficient(
    body: InboundCoefficientBody,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_owner),
):
    row = await db.scalar(select(InboundCoefficient).where(InboundCoefficient.inbound_tag == body.inbound_tag))
    if row is None:
        row = InboundCoefficient(inbound_tag=body.inbound_tag)
        row.used_bytes, row.data_limit, row.limit_reached, row.sync_pending = 0, 0, False, False
        db.add(row)
    was_reached = row.limit_reached
    row.usage_coefficient = body.usage_coefficient
    if body.data_limit is not None:
        row.data_limit = body.data_limit
    if body.reset_usage:
        row.used_bytes = 0
    row.limit_reached = row.data_limit > 0 and row.used_bytes >= row.data_limit
    changed = was_reached != row.limit_reached
    row.sync_pending = row.sync_pending or changed
    result = _inbound_settings(body.inbound_tag, row)
    # 1x with no cap means nothing to store.
    if row.usage_coefficient == 1 and row.data_limit == 0 and not row.sync_pending:
        if row in db.new:
            db.expunge(row)
        else:
            await db.delete(row)
    await db.commit()
    reset_factor_cache()
    if changed:
        from app.jobs.record_usages import apply_pending_inbound_limits

        try:
            await apply_pending_inbound_limits()
        except Exception:
            # sync_pending stays set; the reconcile job retries
            logging.getLogger(__name__).exception("apply_pending_inbound_limits failed")
    return result


@router.get("/coefficient-overview")
async def coefficient_overview(db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(get_current)):
    """List inbound-only traffic coefficients; Host coefficients are unsupported."""
    reset_factor_cache()
    inbounds = await load_factors()
    items = [{"kind": "inbound", "name": tag, "factor": format_factor(value)} for tag, value in inbounds.items()]
    return {"items": items, "mixed": len({item["factor"] for item in items}) > 1}

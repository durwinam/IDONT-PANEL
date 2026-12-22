"""Self-uninstall ITP-Migrator from the server.

Only the standalone ITP-Migrator service and its application directory are removed.
PasarGuard, IDONT-PANEL, Node services, databases, and persistent ITP-Migrator state are untouched.
"""

from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path

INSTALL_DIR = Path("/opt/itp-migrator")
SERVICE_NAME = "itp-migrator"
BACKUP_SERVICE_NAME = ""  # ITP-Migrator does not manage a separate backup service
UNIT_PATH = Path(f"/etc/systemd/system/{SERVICE_NAME}.service")
KEEP_ROOT = Path("/var/lib/pgclockbackup")

_uninstall_tasks: set[asyncio.Task] = set()

# Uninstall only the ITP-Migrator application; persistent state is stored outside INSTALL_DIR.
_UNINSTALL_SCRIPT = r"""#!/bin/bash
set -euo pipefail
systemctl stop __SERVICE__ 2>/dev/null || true
systemctl disable __SERVICE__ 2>/dev/null || true
rm -f __UNIT__
systemctl daemon-reload 2>/dev/null || true
nohup bash -c 'sleep 1; rm -rf __INSTALL_DIR__; rm -rf __TMP__' >/dev/null 2>&1 &
"""


def uninstall_preview() -> dict:
    return {
        "install_dir": str(INSTALL_DIR),
        "service": SERVICE_NAME,
        "backup_service": None,
        "backup_service_kept": True,
        "exists": INSTALL_DIR.exists() or UNIT_PATH.exists(),
        "commands": [
            f"systemctl stop {SERVICE_NAME}",
            f"systemctl disable {SERVICE_NAME}",
            f"rm -f {UNIT_PATH}",
            "systemctl daemon-reload",
            f"rm -rf {INSTALL_DIR}",
        ],
    }


async def schedule_self_uninstall(delay_sec: float = 2.0) -> dict:
    """Stop serving shortly after response, then remove service + files."""
    preview = uninstall_preview()
    task = asyncio.create_task(_do_uninstall(delay_sec))
    _uninstall_tasks.add(task)
    task.add_done_callback(_uninstall_tasks.discard)
    return {**preview, "scheduled": True, "delay_sec": delay_sec}


async def _do_uninstall(delay_sec: float) -> None:
    await asyncio.sleep(delay_sec)
    tmp_dir = Path(tempfile.mkdtemp(prefix="itp-migrator-uninstall-"))
    path = tmp_dir / "uninstall.sh"
    script = _UNINSTALL_SCRIPT
    for placeholder, value in (
        ("__INSTALL_DIR__", str(INSTALL_DIR)),
        ("__SERVICE__", SERVICE_NAME),
        ("__UNIT__", str(UNIT_PATH)),
        ("__TMP__", str(tmp_dir)),
    ):
        script = script.replace(placeholder, value)
    path.write_text(script, encoding="utf-8")
    os.chmod(path, 0o700)
    # Detach so HTTP can finish
    await asyncio.create_subprocess_exec(
        "bash", str(path),
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
        start_new_session=True,
    )

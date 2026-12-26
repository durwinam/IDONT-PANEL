#!/usr/bin/env python3
"""Keep database services when a Compose file is replaced by the canonical (panel-only) one.

usage: compose_preserve.py TARGET_COMPOSE [OLD_COMPOSE ...]
Appends missing top-level services (timescaledb/pgbouncer/pgadmin/...) plus the top-level
networks/volumes they need from the first OLD file that has them. Text-based (no PyYAML)."""
import re, sys
from pathlib import Path

KEEP = ("timescaledb", "pgbouncer", "postgres", "postgresql", "db", "pgadmin", "redis")


def blocks(text):
    """-> (services{name:block}, top{key:block}) from raw text."""
    services, top, cur_top, cur_svc = {}, {}, None, None
    for line in text.splitlines(keepends=True):
        m = re.match(r"^([A-Za-z_][\w-]*):", line)
        if m:
            cur_top, cur_svc = m.group(1), None
            top[cur_top] = line
            continue
        if cur_top == "services":
            s = re.match(r"^  ([A-Za-z0-9_.-]+):\s*$", line)
            if s:
                cur_svc = s.group(1)
                services[cur_svc] = line
                continue
            if cur_svc:
                services[cur_svc] += line
                continue
        if cur_top:
            top[cur_top] += line
    return services, top


def main():
    target = Path(sys.argv[1])
    new_text = target.read_text()
    new_svc, new_top = blocks(new_text)
    for old_path in sys.argv[2:]:
        p = Path(old_path)
        if not p.is_file():
            continue
        old_svc, old_top = blocks(p.read_text())
        missing = [n for n in old_svc if n in KEEP and n not in new_svc]
        if not missing:
            continue
        out = new_text.rstrip("\n") + "\n"
        for n in missing:
            out += "\n" + old_svc[n].rstrip("\n") + "\n"
        for key in ("networks", "volumes"):
            if key in old_top and key not in new_top:
                out += "\n" + old_top[key].rstrip("\n") + "\n"
        target.write_text(out)
        print("preserved:", ", ".join(missing))
        return 0
    print("nothing to preserve")
    return 0


sys.exit(main())

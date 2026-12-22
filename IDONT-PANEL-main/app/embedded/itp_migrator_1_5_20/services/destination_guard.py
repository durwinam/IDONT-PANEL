"""Guards that keep the installed destination's identity and data safe."""

from __future__ import annotations

import re
from pathlib import Path

from app.services.env_migration import parse_sqlalchemy_url, read_env_var

_PG_DATA_TARGETS = ("/var/lib/postgresql", "/home/postgres/pgdata")


def destination_identity(env_text: str) -> dict[str, str]:
    """PostgreSQL login owned by the installed panel (never by a source backup).

    PgBouncer only knows this login, so writing source credentials into .env
    makes the panel fail with "SASL authentication failed".
    """
    url = read_env_var(env_text, "SQLALCHEMY_DATABASE_URL") or ""
    parsed = {}
    if url and "sqlite" not in url.lower():
        parsed = parse_sqlalchemy_url(url, env_text)

    def pick(primary: str, url_key: str, legacy: str) -> str:
        return (
            read_env_var(env_text, primary)
            or parsed.get(url_key)
            or read_env_var(env_text, legacy)
            or ""
        )

    return {
        "user": pick("DB_USER", "user", "POSTGRES_USER"),
        "password": pick("DB_PASSWORD", "password", "POSTGRES_PASSWORD"),
        "database": pick("DB_NAME", "database", "POSTGRES_DB"),
    }


def postgres_host_data_dir(compose_text: str) -> Path | None:
    """Host directory bind-mounted as the TimescaleDB data volume, if explicit."""
    service = re.search(
        r"(?ms)^  timescaledb:[ \t]*\n(.*?)(?=^  [A-Za-z0-9_.-]+:[ \t]*$|^\S|\Z)",
        compose_text or "",
    )
    if not service:
        return None
    for line in service.group(1).splitlines():
        match = re.match(r"""^\s*-\s*["']?(/[^:"'$]+):(/[^:"'\s]+)""", line)
        if match and match.group(2).startswith(_PG_DATA_TARGETS):
            path = Path(match.group(1).rstrip("/"))
            return path if len(path.parts) >= 3 else None
    return None


def assert_safe_to_wipe(compose_text: str, source_dir: Path, destination_dir: Path) -> Path:
    """Return the destination data directory, or refuse if it cannot be proven safe."""
    data_dir = postgres_host_data_dir(compose_text)
    if data_dir is None:
        raise RuntimeError(
            "TimescaleDB data directory could not be read from the destination "
            "docker-compose.yml. Nothing was deleted; align the image version manually."
        )
    if source_dir.resolve() != destination_dir.resolve():
        for name in ("docker-compose.yml", "compose.yml", "compose.yaml"):
            source = source_dir / name
            if not source.is_file():
                continue
            other = postgres_host_data_dir(source.read_text(encoding="utf-8", errors="ignore"))
            if other and other.resolve() == data_dir.resolve():
                raise RuntimeError(
                    f"{data_dir} is also used by the original panel in {source_dir}. "
                    "Refusing to delete it; migrate on a separate server."
                )
    return data_dir

"""Allow-listed subscription-page templates shipped with IDONT PANEL."""
import json
from pathlib import Path

_MANIFEST = Path(__file__).resolve().parents[1] / "templates" / "subscription" / "variants" / "manifest.json"


_FALLBACK = {"original": {"name": "PasarGuard Original", "label": "Original", "template": "subscription/index.html", "preview": "/subscription-templates/original.png"}}
_cache: tuple[float, dict[str, dict[str, str]]] | None = None


def get_subscription_template_catalog() -> dict[str, dict[str, str]]:
    """Return the allow-listed catalog, re-reading the manifest only when it changes on disk."""
    global _cache
    try:
        mtime = _MANIFEST.stat().st_mtime
        if _cache is not None and _cache[0] == mtime:
            return _cache[1]
        data = json.loads(_MANIFEST.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return _FALLBACK
    except (OSError, ValueError):
        return _FALLBACK
    catalog = {key: value for key, value in data.items() if isinstance(value, dict) and value.get("template")}
    catalog = catalog or _FALLBACK
    _cache = (mtime, catalog)
    return catalog


def resolve_subscription_template(key: str | None) -> str | None:
    if not key:
        return None
    entry = get_subscription_template_catalog().get(key)
    return entry.get("template") if entry else None

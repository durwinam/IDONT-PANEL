"""Static regression checks for IDONT feature wiring and bundled subscription templates."""
import ast
import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).resolve().parents[1]


def test_subscription_template_catalog_compiles_and_previews_exist():
    manifest_path = ROOT / "app/templates/subscription/variants/manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert 1 <= len([v for v in manifest.values() if not v.get("group")]) <= 10
    env = Environment(loader=FileSystemLoader(str(ROOT / "app/templates")), autoescape=True)
    env.filters["bytesformat"] = str
    for key, item in manifest.items():
        assert key and item.get("template")
        env.get_template(item["template"])
        assert (ROOT / "app/templates" / item["template"]).is_file()
        preview = item.get("preview")
        if preview:
            assert (ROOT / "dashboard/public" / preview.lstrip("/")).is_file()
    assert manifest["original"]["label"] == "Original"


def test_new_feature_routers_are_registered():
    source = (ROOT / "app/routers/__init__.py").read_text(encoding="utf-8")
    for module in ("external_resource", "operator_mtproto", "suboperators", "subscription_templates"):
        assert module in source


def test_migration_graph_has_one_head_and_no_missing_parent():
    revisions = {}
    parents = {}
    for path in (ROOT / "app/db/migrations/versions").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        values = {}
        for node in tree.body:
            targets = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, ast.AnnAssign) and node.value is not None:
                targets = [node.target]  # e.g. `revision: str = "abc"`
            for target in targets:
                if isinstance(target, ast.Name) and target.id in {"revision", "down_revision"}:
                    values[target.id] = ast.literal_eval(node.value)
        if "revision" in values:
            revisions[values["revision"]] = path
            parents[values["revision"]] = values.get("down_revision")
    children = set()
    for revision, parent in parents.items():
        for item in parent if isinstance(parent, tuple) else (parent,):
            if item:
                assert item in revisions, f"{revision} references missing parent {item}"
                children.add(item)
    heads = set(revisions) - children
    assert heads == {"c9f5a2e37b46"}


def test_external_resources_and_operator_proxy_routes_are_present():
    external = (ROOT / "app/routers/external_resource.py").read_text(encoding="utf-8")
    mtproto = (ROOT / "app/routers/operator_mtproto.py").read_text(encoding="utf-8")
    for verb in ("@router.get", "@router.post", "@router.put", "@router.delete"):
        assert verb in external
        assert verb in mtproto
    subscription = (ROOT / "app/operation/subscription.py").read_text(encoding="utf-8")
    assert "subscription_additional_links(db, db_user)" in subscription
    assert "ConfigFormat.links_base64" in subscription


def test_remote_node_tls_uses_node_local_endpoint_and_patch_is_bundled():
    node_router = (ROOT / "app/routers/node.py").read_text(encoding="utf-8")
    inbound_ui = (ROOT / "dashboard/src/features/core-editor/components/xray/xray-inbounds-section.tsx").read_text(encoding="utf-8")
    node_patch = ROOT / "integrations/IDONT-NODE-0.2.2/0001-node-local-ssl-certificate-discovery.patch"
    assert '"/system/ssl-certificates"' in node_router
    assert "`/api/node/${nodeId}/system/ssl-certificates`" in inbound_ui
    assert node_patch.is_file()
    patch_text = node_patch.read_text(encoding="utf-8")
    assert "tls.LoadX509KeyPair" in patch_text
    assert "SslCertFile" in patch_text and "SslKeyFile" in patch_text


def test_release_metadata_is_consistent():
    v = (ROOT / "IDONT_PANEL_VERSION").read_text().strip()
    assert (ROOT / "IDONT_PANEL_RELEASE").read_text().strip() == v
    assert f'__version__ = "{v}"' in (ROOT / "app/version.py").read_text()
    assert f'"version": "{v}"' in (ROOT / "dashboard/package.json").read_text()
    assert 'NodeVersion = "0.2.2"' in (ROOT / "integrations/IDONT-NODE-0.2.2/0001-node-local-ssl-certificate-discovery.patch").read_text()

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_neoexit_helper_uses_official_installer_and_noninteractive_upgrade():
    helper = (ROOT / "scripts/neoexit-auto.sh").read_text()
    assert "raw.githubusercontent.com/neoauroraproject/neoexit/main/install.sh" in helper
    assert '"$TMP_DIR/neoexit-install.sh" --upgrade' in helper
    assert "neoexit-install-status.json" in helper
    assert "neoauroraproject/neoexit" in helper


def test_install_and_update_call_neoexit_hook_after_panel_success():
    install = (ROOT / "install.sh").read_text()
    update = (ROOT / "update.sh").read_text()
    assert "run_neoexit_auto_install install" in install
    assert 'exec bash "$SOURCE_DIR/update.sh" --app-dir "$APP_DIR"' in install
    assert 'scripts/neoexit-auto.sh" update' in update
    # The update hook must be after the runtime health/version verification.
    assert update.index('runtime_version" == "$TARGET_VERSION"') < update.index('scripts/neoexit-auto.sh" update')

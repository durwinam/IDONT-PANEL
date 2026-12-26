"""Migrate an original PasarGuard full backup into the installed IDONT-PANEL target.

This adapter deliberately uses the same hardened restore pipeline as Pro restore,
while keeping the source operation separate in the API/UI. It never writes to the
original /opt/pasarguard installation; the destination is configured by app.config.
"""
from __future__ import annotations

from app.services.migrators.base import BaseMigrator
from app.services.pg_restore import analyze_pasarguard_backup, _run_restore
from app.services.prerequisites import is_pasarguard_installed


class PasarguardToProMigrator(BaseMigrator):
    async def run(self, params: dict) -> dict:
        upload_id = params.get("upload_id")
        bundle_id = params.get("upload_bundle_id")
        if upload_id:
            analysis = analyze_pasarguard_backup(upload_id=upload_id)
        elif bundle_id:
            # Migration Center stores the full source archive under upload_bundle_id.
            # Resolve the original ZIP; do not pass its extracted workspace as a ZIP.
            from app.services.upload_bundle import get_bundle_zip_path

            archive_path = get_bundle_zip_path(str(bundle_id))
            analysis = analyze_pasarguard_backup(path=archive_path)
        else:
            raise RuntimeError("A full original PasarGuard backup ZIP is required")
        if not is_pasarguard_installed():
            raise RuntimeError("IDONT-PANEL must be installed and running as the destination")

        self.job.set_progress(5, "Analyzing original PasarGuard backup...")
        if not analysis.get("ok"):
            reasons = [w.get("en") for w in analysis.get("warnings", []) if w.get("en")]
            raise RuntimeError("Original PasarGuard backup validation failed: " + "; ".join(reasons))

        family = analysis.get("source_family", "unknown")
        if family == "pasarguardpro":
            raise RuntimeError(
                "This archive is a IDONT-PANEL backup. Use Pro Restore Center instead of source migration."
            )

        self.job.log("Source: original PasarGuard backup")
        self.job.log("Destination: installed IDONT-PANEL")
        self.job.log("The original panel installation is not modified by this migration adapter.")
        self.job.set_progress(12, "Starting validated migration into IDONT-PANEL...")

        restore_params = {
            **params,
            "target_db": analysis.get("installed_db") or params.get("target_db"),
            "skip_bad_user_rows": False,
            "disable_nodes_after_restore": bool(params.get("disable_nodes_after_restore", False)),
            "_bridge_source": "original_pasarguard",
        }
        await _run_restore(self.job, restore_params, analysis)
        if self.job.status == "error":
            detail = (self.job.result or {}).get("error") or self.job.message or "Migration failed"
            raise RuntimeError(detail)

        result = dict(self.job.result or {})
        result.update({
            "source_panel": "pasarguard",
            "target_panel": "pasarguardpro",
            "operation": "migration",
            "original_source_preserved": True,
        })
        return result

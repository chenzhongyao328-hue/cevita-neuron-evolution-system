from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

import cevita.cleanup as cleanup_module
from cevita.cleanup import audit_cleanup, run_cleanup
from cevita.config import CevitaPaths
from cevita.store import CevitaStore


def main() -> None:
    root = Path(tempfile.mkdtemp(prefix="cevita-cleanup-test-"))
    previous_profile = os.environ.get("CEVITA_TEST_USERPROFILE")
    previous_download_min = os.environ.get("CEVITA_CLEANUP_DOWNLOAD_MIN_BYTES")
    try:
        home = root / "runtime"
        project = root / "project"
        archive = root / "archive"
        user_profile = root / "profile"
        os.environ["CEVITA_TEST_USERPROFILE"] = str(user_profile)
        os.environ["CEVITA_CLEANUP_DOWNLOAD_MIN_BYTES"] = "1"

        (project / "cevita_runtime_test").mkdir(parents=True)
        (project / "cevita_runtime_test" / "x.txt").write_text("test runtime", encoding="utf-8")
        (project / ".tmp_plugin_scaffold").mkdir()
        (project / "output" / "playwright").mkdir(parents=True)
        (project / "output" / "playwright" / "shot.png").write_bytes(b"fakepng")
        (project / "cevita_visualizer" / "dist").mkdir(parents=True)
        (project / "cevita_visualizer" / "dist" / "index.html").write_text("build", encoding="utf-8")
        (user_profile / "Downloads").mkdir(parents=True)
        (user_profile / "Downloads" / "Win11_test.iso").write_bytes(b"iso")
        browser_cache = user_profile / "AppData" / "Local" / "Google" / "Chrome" / "User Data" / "Default" / "Cache"
        browser_cache.mkdir(parents=True)
        (browser_cache / "cache.bin").write_bytes(b"cache")

        paths = CevitaPaths.from_home(home)
        CevitaStore(paths).init()

        audit = audit_cleanup(paths, project_root=str(project), archive_root=str(archive), write_report=True)
        assert audit["ok"] is True
        assert audit["c_drive_steward_enabled"] is True
        assert audit["candidate_count"] >= 6
        assert audit["auto_reclaimable_bytes"] > 0
        kinds = {item["kind"] for item in audit["candidates"]}
        assert "download-installer-or-image" in kinds
        assert "regenerable-user-cache" in kinds

        dry = run_cleanup(paths, project_root=str(project), archive_root=str(archive), move_generated=True, execute=False)
        assert dry["mode"] == "dry-run"
        assert (project / "cevita_runtime_test").exists()

        executed = run_cleanup(paths, project_root=str(project), archive_root=str(archive), move_generated=True, execute=True)
        assert executed["mode"] == "execute"
        assert executed["executed_count"] >= 4
        assert not (project / "cevita_runtime_test").exists()
        assert not (project / ".tmp_plugin_scaffold").exists()
        assert not (project / "output" / "playwright").exists()
        assert (user_profile / "Downloads" / "Win11_test.iso").exists()
        assert not browser_cache.exists()
        assert archive.exists()
        assert (paths.reports / "cleanup_latest.json").exists()

        (project / "output" / "server").mkdir(parents=True)
        (project / "output" / "server" / "locked.log").write_text("running", encoding="utf-8")
        real_move = cleanup_module.shutil.move

        def locked_move(src: str, dst: str) -> str:
            if src.endswith(str(project / "output" / "server")):
                raise PermissionError("simulated running log lock")
            return real_move(src, dst)

        cleanup_module.shutil.move = locked_move
        try:
            locked = run_cleanup(paths, project_root=str(project), archive_root=str(archive), move_generated=True, execute=True)
        finally:
            cleanup_module.shutil.move = real_move

        locked_results = {item["result"] for item in locked["actions"]}
        assert "in-use-skipped" in locked_results
        assert (project / "output" / "server").exists()

        print(
            json.dumps(
                {
                    "ok": True,
                    "candidates": audit["candidate_count"],
                    "executed_count": executed["executed_count"],
                    "archive": str(archive),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    finally:
        if previous_profile is None:
            os.environ.pop("CEVITA_TEST_USERPROFILE", None)
        else:
            os.environ["CEVITA_TEST_USERPROFILE"] = previous_profile
        if previous_download_min is None:
            os.environ.pop("CEVITA_CLEANUP_DOWNLOAD_MIN_BYTES", None)
        else:
            os.environ["CEVITA_CLEANUP_DOWNLOAD_MIN_BYTES"] = previous_download_min
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()


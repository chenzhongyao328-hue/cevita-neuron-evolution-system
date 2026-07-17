from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from cevita.config import CevitaPaths
from cevita.permission_requests import approve_permission_request, create_permission_request


def main() -> int:
    tmp_root = Path(tempfile.mkdtemp(prefix="cevita_owner_prompt_hotfix_"))
    try:
        paths = CevitaPaths.from_home(tmp_root)
        paths.permissions.mkdir(parents=True, exist_ok=True)
        assert not paths.owner_auth.exists()

        request = create_permission_request(
            paths,
            actions=["install.run"],
            target_paths=[str(tmp_root)],
            purpose="owner password prompt hotfix local installer confirmation",
            requester="test",
        )
        assert request["ok"] is True
        approval = approve_permission_request(
            paths,
            request_id=request["request"]["request_id"],
            minutes=15,
            note="local confirmation without initialized owner password",
            local_confirmation=True,
            confirmation_source="test_local_gui_yes_no",
        )
        assert approval["ok"] is True, approval
        assert approval["request"]["status"] == "approved"
        assert paths.owner_session.exists()
        session = json.loads(paths.owner_session.read_text(encoding="utf-8"))
        assert session["confirmation"] == "test_local_gui_yes_no"
        assert session["password_used"] is False

        bypass = create_permission_request(
            paths,
            actions=["security.bypass"],
            target_paths=[str(tmp_root)],
            purpose="L4 must not be approved by local GUI confirmation",
            requester="test",
        )
        l4_approval = approve_permission_request(
            paths,
            request_id=bypass["request"]["request_id"],
            minutes=15,
            local_confirmation=True,
            confirmation_source="test_local_gui_yes_no",
        )
        assert l4_approval["ok"] is False
        assert l4_approval["reason"] == "unsupported_high_risk_action"

        print(json.dumps({"ok": True, "home": str(tmp_root)}, ensure_ascii=False, indent=2))
        return 0
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())

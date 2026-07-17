from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "cevita_core" if (ROOT / "cevita_core").exists() else Path(__file__).resolve().parents[1]
HOME = ROOT / "cevita_runtime_delivery_protocol_test"


def env() -> dict[str, str]:
    return {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUTF8": "1",
        "PYTHONPATH": str(CORE),
    }


def run_cmd(*args: str) -> dict:
    result = subprocess.run(
        [sys.executable, "-m", "cevita.cli", "--home", str(HOME), "--json", *args],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=env(),
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError(f"command failed: {result.stdout}\n{result.stderr}")
    return json.loads(result.stdout)


def main() -> int:
    if HOME.exists():
        shutil.rmtree(HOME)
    run_cmd("init")
    operating_rules = HOME / "core" / "operating_rules.md"
    operating_rules.write_text(
        operating_rules.read_text(encoding="utf-8-sig")
        + "\nCevita Delivery Evidence Protocol requires cleanup_audit evidence before final delivery.\n",
        encoding="utf-8-sig",
    )
    payload = run_cmd("delivery-protocol", "--task", "smoke delivery", "--project-root", str(ROOT))
    assert payload["ok"] is True
    ids = {item["id"] for item in payload["required_evidence"]}
    assert "build_or_syntax_check" in ids
    assert "quality_gate" in ids
    assert "cleanup_audit" in ids
    assert Path(payload["report_path"]).exists()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

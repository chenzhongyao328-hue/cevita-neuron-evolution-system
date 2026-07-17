from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEST_ROOT = ROOT / "tests"


def main() -> int:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(ROOT) if not existing else os.pathsep.join([str(ROOT), existing])
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    tests = sorted(
        path
        for path in TEST_ROOT.glob("*_test.py")
        if path.name != Path(__file__).name
    )
    results: list[dict[str, object]] = []
    for test in tests:
        completed = subprocess.run(
            [sys.executable, str(test)],
            cwd=str(ROOT),
            env=env,
            text=True,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        results.append(
            {
                "test": test.name,
                "ok": completed.returncode == 0,
                "returncode": completed.returncode,
                "stdout": completed.stdout[-4000:].strip(),
                "stderr": completed.stderr[-4000:].strip(),
            }
        )

    compile_result = subprocess.run(
        [sys.executable, "-m", "compileall", "-q", str(ROOT / "cevita")],
        cwd=str(ROOT),
        env=env,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    results.append(
        {
            "test": "compileall",
            "ok": compile_result.returncode == 0,
            "returncode": compile_result.returncode,
            "stdout": compile_result.stdout[-4000:].strip(),
            "stderr": compile_result.stderr[-4000:].strip(),
        }
    )

    payload = {
        "ok": all(bool(item["ok"]) for item in results),
        "python": sys.executable,
        "core_root": str(ROOT),
        "test_count": len(tests),
        "results": results,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

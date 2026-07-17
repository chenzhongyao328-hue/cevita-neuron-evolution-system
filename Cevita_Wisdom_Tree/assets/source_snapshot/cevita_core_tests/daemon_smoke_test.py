from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def post_json(url: str, payload: dict) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    project_root = Path(os.environ.get("CEVITA_PROJECT_ROOT", str(repo))).resolve()
    module_root = repo / "cevita_core" if (repo / "cevita_core").exists() else Path(__file__).resolve().parents[1]
    home = repo / "cevita_runtime_daemon_test"
    if home.exists():
        import shutil

        shutil.rmtree(home)
    port = free_port()
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = str(module_root)
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(home),
            "serve",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--project-root",
            str(project_root),
            "--quiet",
        ],
        cwd=str(project_root),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                health = get_json(f"{base}/health")
                break
            except Exception:
                time.sleep(0.2)
        else:
            stderr = proc.stderr.read() if proc.stderr else ""
            raise AssertionError(f"daemon did not start; stderr={stderr}")

        assert health["ok"] is True
        added = post_json(
            f"{base}/memory/add",
            {"type": "fact", "project": "cevita", "text": "daemon smoke test memory"},
        )
        assert added["memory_id"].startswith("mem-")
        found = post_json(f"{base}/memory/search", {"query": "daemon", "project": "cevita"})
        assert found["results"]
        startup = get_json(f"{base}/startup?project=cevita&task=daemon-smoke")
        assert "Cevita Startup Context" in startup["startup_context"]
        preflight = post_json(f"{base}/permission/preflight", {"actions": ["file.write"], "paths": [str(home / "x.txt")]})
        assert preflight["preflight"]["risk_level"] == "L1"
        self_check = get_json(f"{base}/self-check")
        assert self_check["ok"] is True
        cleanup = get_json(f"{base}/cleanup/audit")
        assert cleanup["ok"] is True
        print(json.dumps({"ok": True, "url": base, "home": str(home)}, ensure_ascii=False, indent=2))
    finally:
        proc.kill()
        proc.wait(timeout=10)


if __name__ == "__main__":
    main()


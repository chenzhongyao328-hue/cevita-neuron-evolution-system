from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


def resolve_config_path() -> Path:
    if len(sys.argv) > 1:
        return Path(sys.argv[1]).expanduser().resolve()

    repo = Path(__file__).resolve().parents[2]
    profile = Path(os.environ.get("USERPROFILE") or Path.home())
    candidates = [
        repo / "plugins" / "cevita" / ".mcp.json",
        profile / "cevita_marketplace" / "plugins" / "cevita" / ".mcp.json",
    ]
    cache_root = profile / ".codex" / "plugins" / "cache" / "personal" / "cevita"
    if cache_root.exists():
        candidates.extend(sorted(cache_root.glob("*/.mcp.json"), reverse=True))
    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()
    searched = "\n".join(f"- {candidate}" for candidate in candidates)
    raise FileNotFoundError(f"Cannot locate the active Cevita .mcp.json. Searched:\n{searched}")


def rpc(proc: subprocess.Popen[str], method: str, params: dict[str, Any] | None = None, request_id: int = 1) -> dict[str, Any]:
    assert proc.stdin is not None
    assert proc.stdout is not None
    request: dict[str, Any] = {"jsonrpc": "2.0", "id": request_id, "method": method}
    if params is not None:
        request["params"] = params
    proc.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
    proc.stdin.flush()
    line = proc.stdout.readline()
    if not line:
        stderr = proc.stderr.read() if proc.stderr else ""
        raise AssertionError(f"missing MCP response for {method}; stderr={stderr}")
    response = json.loads(line)
    if "error" in response:
        raise AssertionError(response["error"])
    return response["result"]


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    config_path = resolve_config_path()
    payload = json.loads(config_path.read_text(encoding="utf-8-sig"))
    server = payload["mcpServers"]["cevita"]
    command = os.path.expandvars(server["command"])
    args = [os.path.expandvars(str(arg)) for arg in server.get("args", [])]
    env = os.environ.copy()
    for key, value in server.get("env", {}).items():
        env[key] = os.path.expandvars(str(value))
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    proc = subprocess.Popen(
        [command, *args],
        cwd=str(repo),
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    try:
        init = rpc(
            proc,
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "cevita-mcp-config-smoke", "version": "0"},
            },
            request_id=1,
        )
        assert init["serverInfo"]["name"] == "cevita"
        tools = rpc(proc, "tools/list", request_id=2)["tools"]
        names = {tool["name"] for tool in tools}
        assert "cevita_get_startup_context" in names
        assert "cevita_self_check" in names
        assert "cevita_self_evolution_status" in names
        assert "cevita_cleanup_audit" in names
        assert "cevita_normalize_text" in names
        assert "cevita_quality_gate" in names
        assert "cevita_system_diagnostics" in names
        assert "cevita_permission_request" in names
        assert "cevita_permission_approve" in names
        assert "cevita_permission_deny" in names
        assert "cevita_permission_prompt" in names
        assert "cevita_problem_loop_status" in names
        assert "cevita_life_status" in names
        assert "cevita_life_tick" in names
        prompts = rpc(proc, "prompts/list", request_id=4)["prompts"]
        prompt_names = {prompt["name"] for prompt in prompts}
        assert "cevita_startup" in prompt_names
        startup_prompt = rpc(
            proc,
            "prompts/get",
            {
                "name": "cevita_startup",
                "arguments": {"project": "cevita", "task": "MCP config prompt smoke"},
            },
            request_id=5,
        )
        assert "Cevita Startup Context" in startup_prompt["messages"][0]["content"]["text"]
        health = rpc(proc, "tools/call", {"name": "cevita_health", "arguments": {}}, request_id=3)
        structured = health["structuredContent"]
        assert structured["ok"] is True
        assert structured["home"] == env["CEVITA_HOME"]
        life = rpc(
            proc,
            "tools/call",
            {"name": "cevita_life_status", "arguments": {"event": "mcp-config-smoke", "write_report": False}},
            request_id=6,
        )["structuredContent"]
        assert life["identity"]["public_name"].startswith("Cevita")
        assert life["health"]["score"] >= 30
        print(
            json.dumps(
                {
                    "ok": True,
                    "config": str(config_path),
                    "command": command,
                    "tool_count": len(names),
                    "prompt_count": len(prompt_names),
                    "home": structured["home"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    finally:
        proc.kill()
        proc.wait(timeout=10)


if __name__ == "__main__":
    main()


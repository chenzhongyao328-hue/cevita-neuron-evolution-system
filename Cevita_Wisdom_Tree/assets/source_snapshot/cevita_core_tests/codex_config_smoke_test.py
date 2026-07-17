from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path


def normalize_windows_extended_path(value: str) -> str:
    return value[4:] if value.startswith("\\\\?\\") else value


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    project_root = Path(os.environ.get("CEVITA_PROJECT_ROOT", str(repo))).resolve()
    module_root = repo / "cevita_core" if (repo / "cevita_core").exists() else Path(__file__).resolve().parents[1]
    config_path = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else Path.home() / ".codex" / "config.toml"

    config = tomllib.loads(config_path.read_text(encoding="utf-8-sig"))
    marketplaces = config.get("marketplaces", {})
    plugins = config.get("plugins", {})

    personal_marketplace = marketplaces.get("personal")
    assert personal_marketplace, "missing [marketplaces.personal] in Codex config"
    assert personal_marketplace.get("source_type") == "local"
    marketplace_root = Path(normalize_windows_extended_path(str(personal_marketplace.get("source", "")))).expanduser().resolve()
    assert marketplace_root.exists(), f"personal marketplace root missing: {marketplace_root}"
    assert plugins.get("cevita@personal", {}).get("enabled") is True
    assert plugins.get("cevita@personal", {}).get("mcp_servers", {}).get("cevita", {}).get("enabled") is True
    agents_path = Path.home() / ".codex" / "AGENTS.md"
    assert agents_path.exists(), "missing global Codex AGENTS.md"
    agents_text = agents_path.read_text(encoding="utf-8-sig")
    assert "Cevita" in agents_text and "能力进化体" in agents_text
    assert "$home" in agents_text and "$HOME" in agents_text
    skills_root = Path.home() / ".codex" / "skills"
    assert (skills_root / "cevita-orchestrator" / "SKILL.md").exists(), "missing global Cevita orchestrator skill"

    marketplace_candidates = [
        marketplace_root / "plugins" / "marketplace.json",
        marketplace_root / ".agents" / "plugins" / "marketplace.json",
        Path.home() / ".agents" / "plugins" / "marketplace.json",
    ]
    marketplace_path = next((candidate for candidate in marketplace_candidates if candidate.exists()), marketplace_candidates[0])
    marketplace = json.loads(marketplace_path.read_text(encoding="utf-8"))
    assert marketplace.get("name") == "personal"
    entries = {entry.get("name"): entry for entry in marketplace.get("plugins", [])}
    cevita_entry = entries.get("cevita")
    assert cevita_entry, "cevita missing from personal marketplace"
    assert cevita_entry["source"]["source"] == "local"
    assert cevita_entry["source"]["path"] == "./plugins/cevita"

    personal_plugin = marketplace_root / "plugins" / "cevita"
    if not personal_plugin.exists():
        personal_plugin = Path.home() / "plugins" / "cevita"
    personal_mcp = personal_plugin / ".mcp.json"
    plugin_json = json.loads((personal_plugin / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert plugin_json["name"] == "cevita"
    assert plugin_json["skills"] == "./skills/"
    assert plugin_json["mcpServers"] == "./.mcp.json"
    assert personal_mcp.exists()

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    smoke = subprocess.run(
        [sys.executable, str(module_root / "tests" / "mcp_config_smoke_test.py"), str(personal_mcp)],
        cwd=str(project_root),
        env=env,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    mcp_result = json.loads(smoke.stdout)
    assert mcp_result["ok"] is True
    assert mcp_result["tool_count"] >= 10
    assert mcp_result["prompt_count"] >= 1

    print(
        json.dumps(
            {
                "ok": True,
                "codex_config": str(config_path),
                "marketplace_root": str(marketplace_root),
                "personal_marketplace": str(marketplace_path),
                "personal_plugin": str(personal_plugin),
                "global_agents": str(agents_path),
                "global_skill": str(skills_root / "cevita-orchestrator" / "SKILL.md"),
                "mcp_tool_count": mcp_result["tool_count"],
                "mcp_prompt_count": mcp_result["prompt_count"],
                "mcp_home": mcp_result["home"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()


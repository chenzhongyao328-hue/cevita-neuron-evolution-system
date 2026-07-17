from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


PRODUCT = "Cevita / 能力进化体"


def source_roots(project_root: Path) -> tuple[Path, Path]:
    core_candidates = [project_root / "cevita_core", project_root / "core"]
    profile = Path(os.environ.get("USERPROFILE", str(Path.home())))
    plugin_candidates = [
        project_root / "plugins" / "cevita",
        profile / "cevita_marketplace" / "plugins" / "cevita",
    ]
    core = next((path for path in core_candidates if (path / "cevita" / "__init__.py").exists()), None)
    plugin = next((path for path in plugin_candidates if (path / ".codex-plugin" / "plugin.json").exists()), None)
    if core is None:
        raise FileNotFoundError(f"Cevita core source is missing under {project_root}")
    if plugin is None:
        raise FileNotFoundError(f"Cevita plugin source is missing under {project_root}")
    return core.resolve(), plugin.resolve()


def default_paths(system: str) -> tuple[Path, Path, Path]:
    if system == "Windows":
        if Path("D:/").exists():
            base = Path("D:/Cevita")
        else:
            local = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
            base = local / "Cevita"
    else:
        base = Path.home() / "Cevita"
    marketplace = Path.home() / "cevita_marketplace"
    return base / "runtime", base / "core", marketplace / "plugins" / "cevita"


def safe_target(path: Path) -> Path:
    resolved = path.expanduser().resolve()
    forbidden = {Path(resolved.anchor), Path.home().resolve()}
    if resolved in forbidden or len(resolved.parts) < 3:
        raise ValueError(f"Refusing unsafe install target: {resolved}")
    return resolved


def copy_with_backup(source: Path, destination: Path, backup_root: Path) -> str:
    source = source.resolve()
    destination = safe_target(destination)
    if source == destination:
        return "source-is-installed-target"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        backup_root.mkdir(parents=True, exist_ok=True)
        backup = backup_root / destination.name
        if backup.exists():
            shutil.rmtree(backup)
        shutil.move(str(destination), str(backup))
    shutil.copytree(
        source,
        destination,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".git", ".pytest_cache", "*.egg-info"),
    )
    return "installed"


def write_plugin_mcp(plugin_root: Path, python_exe: Path, core_root: Path, runtime_root: Path) -> None:
    payload = {
        "mcpServers": {
            "cevita": {
                "command": str(python_exe),
                "args": ["-m", "cevita.mcp_server"],
                "env": {
                    "CEVITA_HOME": str(runtime_root),
                    "PYTHONPATH": str(core_root),
                    "PYTHONUTF8": "1",
                    "PYTHONIOENCODING": "utf-8",
                },
            }
        }
    }
    (plugin_root / ".mcp.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def update_marketplace(marketplace_root: Path) -> Path:
    manifest = marketplace_root / ".agents" / "plugins" / "marketplace.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "name": "personal",
        "interface": {"displayName": "Personal"},
        "plugins": [
            {
                "name": "cevita",
                "source": {"source": "local", "path": "./plugins/cevita"},
                "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                "category": "Productivity",
            }
        ],
    }
    if manifest.exists():
        try:
            existing = json.loads(manifest.read_text(encoding="utf-8-sig"))
            plugins = [item for item in existing.get("plugins", []) if item.get("name") != "cevita"]
            plugins.append(payload["plugins"][0])
            existing["name"] = existing.get("name") or "personal"
            existing.setdefault("interface", {"displayName": "Personal"})
            existing["plugins"] = plugins
            payload = existing
        except (json.JSONDecodeError, OSError):
            pass
    manifest.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def toml_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def upsert_toml_table(text: str, header: str, fields: dict[str, str]) -> str:
    block_lines = [header, *[f"{key} = {value}" for key, value in fields.items()]]
    block = "\n".join(block_lines)
    pattern = re.compile(rf"(?ms)^{re.escape(header)}\s*$.*?(?=^\[|\Z)")
    if pattern.search(text):
        return pattern.sub(block + "\n\n", text, count=1)
    suffix = "" if not text.strip() else "\n\n"
    return text.rstrip() + suffix + block + "\n"


def update_codex_config(marketplace_root: Path) -> Path:
    codex_root = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))).expanduser()
    config = codex_root / "config.toml"
    codex_root.mkdir(parents=True, exist_ok=True)
    original = config.read_text(encoding="utf-8-sig") if config.exists() else ""
    if config.exists():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(config, config.with_name(f"config.toml.backup_{stamp}"))
    updated = upsert_toml_table(
        original,
        "[marketplaces.personal]",
        {
            "source_type": '"local"',
            "source": toml_literal(str(marketplace_root)),
        },
    )
    updated = upsert_toml_table(updated, '[plugins."cevita@personal"]', {"enabled": "true"})
    updated = upsert_toml_table(
        updated,
        '[plugins."cevita@personal".mcp_servers.cevita]',
        {"enabled": "true", "default_tools_approval_mode": '"approve"'},
    )
    config.write_text(updated, encoding="utf-8")
    return config


def run_core_check(python_exe: Path, core_root: Path, runtime_root: Path) -> dict[str, object]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(core_root)
    env["CEVITA_HOME"] = str(runtime_root)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    command = [
        str(python_exe),
        "-m",
        "cevita.cli",
        "--home",
        str(runtime_root),
        "--json",
        "self-check",
    ]
    completed = subprocess.run(
        command,
        cwd=str(core_root),
        env=env,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return {
        "ok": completed.returncode == 0,
        "returncode": completed.returncode,
        "stdout": completed.stdout[-8000:].strip(),
        "stderr": completed.stderr[-8000:].strip(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=f"Install {PRODUCT} from the universal tester package.")
    parser.add_argument("--cevita-home", default="")
    parser.add_argument("--core-install-path", default="")
    parser.add_argument("--plugin-install-path", default="")
    parser.add_argument("--python-exe", default=sys.executable)
    parser.add_argument("--skip-codex-config", action="store_true")
    parser.add_argument("--skip-smoke-test", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent
    source_core, source_plugin = source_roots(project_root)
    system = platform.system()
    default_runtime, default_core, default_plugin = default_paths(system)
    runtime_root = safe_target(Path(args.cevita_home) if args.cevita_home else default_runtime)
    core_root = safe_target(Path(args.core_install_path) if args.core_install_path else default_core)
    plugin_root = safe_target(Path(args.plugin_install_path) if args.plugin_install_path else default_plugin)
    python_exe = Path(args.python_exe).expanduser().resolve()
    if not python_exe.exists():
        raise FileNotFoundError(f"Python executable does not exist: {python_exe}")

    runtime_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_root = runtime_root / "upgrade_backups" / f"install_{stamp}"
    core_result = copy_with_backup(source_core, core_root, backup_root / "core")
    plugin_result = copy_with_backup(source_plugin, plugin_root, backup_root / "plugin")
    write_plugin_mcp(plugin_root, python_exe, core_root, runtime_root)

    marketplace_root = plugin_root.parents[1]
    marketplace_manifest = update_marketplace(marketplace_root)
    codex_config = None if args.skip_codex_config else update_codex_config(marketplace_root)

    record = {
        "product": PRODUCT,
        "installed_at": datetime.now(timezone.utc).isoformat(),
        "platform": system,
        "python": str(python_exe),
        "runtime": str(runtime_root),
        "core": str(core_root),
        "plugin": str(plugin_root),
        "marketplace_manifest": str(marketplace_manifest),
        "codex_config": str(codex_config) if codex_config else "skipped",
        "core_result": core_result,
        "plugin_result": plugin_result,
    }
    record_path = runtime_root / "reports" / "installation" / "latest.json"
    record_path.parent.mkdir(parents=True, exist_ok=True)
    record_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    check = {"ok": True, "skipped": True} if args.skip_smoke_test else run_core_check(python_exe, core_root, runtime_root)
    payload = {"ok": bool(check.get("ok")), "installation": record, "self_check": check}
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"{PRODUCT} installation {'completed' if payload['ok'] else 'failed'}.")
        print(f"Core: {core_root}")
        print(f"Runtime: {runtime_root}")
        print(f"Plugin: {plugin_root}")
        print("Restart Codex after installation so the refreshed plugin and MCP server are loaded.")
        if not payload["ok"]:
            print(check.get("stderr") or check.get("stdout") or "Self-check failed.")
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from . import __version__
from .config import CevitaPaths
from .local_compute import local_compute_status, write_local_compute_report
from .memory_tree import export_memory_tree
from .mini_model import run_idle_evolution_cycle, update_mini_model
from .privacy import can_capture_file_metadata, load_privacy_policy, privacy_status
from .store import CevitaStore, MemoryRecord, utc_now


def _load_state(paths: CevitaPaths) -> dict[str, Any]:
    if not paths.resident_state.exists():
        return {"version": 1, "ticks": 0, "projects": {}}
    try:
        return json.loads(paths.resident_state.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError:
        return {"version": 1, "ticks": 0, "projects": {}}


def _save_state(paths: CevitaPaths, state: dict[str, Any]) -> None:
    paths.resident_state.parent.mkdir(parents=True, exist_ok=True)
    paths.resident_state.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def _project_key(path: Path) -> str:
    name = path.name.strip()
    return name or "workspace"


def detect_codex_activity() -> dict[str, Any]:
    import platform
    import subprocess

    system = platform.system().lower()
    processes: list[dict[str, Any]] = []
    try:
        if system == "windows":
            proc = subprocess.run(
                ["tasklist", "/fo", "csv", "/nh"],
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                check=False,
            )
            for line in proc.stdout.splitlines():
                raw = [part.strip().strip('"') for part in line.split('","')]
                if len(raw) < 2:
                    continue
                name = raw[0].lower()
                if "codex" in name:
                    processes.append({"name": raw[0], "pid": raw[1]})
        else:
            proc = subprocess.run(
                ["ps", "-axo", "pid=,comm="],
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                check=False,
            )
            for line in proc.stdout.splitlines():
                stripped = line.strip()
                if not stripped:
                    continue
                parts = stripped.split(None, 1)
                pid = parts[0]
                name = parts[1] if len(parts) > 1 else ""
                if "codex" in name.lower():
                    processes.append({"name": name, "pid": pid})
    except Exception as exc:  # noqa: BLE001
        return {"running": False, "processes": [], "error": str(exc), "content_read": False}
    return {"running": bool(processes), "processes": processes[:20], "content_read": False}


def detect_local_compute_profile(paths: CevitaPaths, policy: dict[str, Any], state: dict[str, Any] | None = None) -> dict[str, Any]:
    return local_compute_status(paths, policy=policy, last_gpu_cycle_at=(state or {}).get("last_idle_gpu_cycle_at"))


def _idle_gpu_cycle_due(state: dict[str, Any], local_compute: dict[str, Any]) -> bool:
    idle_policy = local_compute.get("idle", {}).get("policy", {})
    interval = int(idle_policy.get("gpu_cycle_interval_seconds", 3600) or 3600)
    previous = str(state.get("last_idle_gpu_cycle_at") or "")
    if not previous:
        return True
    try:
        from datetime import datetime

        last_ts = datetime.fromisoformat(previous.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return True
    return time.time() - last_ts >= max(600, interval)


def scan_project_metadata(paths: CevitaPaths, roots: list[str], *, max_files: int = 200) -> dict[str, Any]:
    policy = load_privacy_policy(paths)
    projects: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for raw_root in roots:
        root = Path(raw_root).expanduser()
        if not root.exists():
            skipped.append({"path": str(root), "reason": "missing"})
            continue
        if not can_capture_file_metadata(root, policy):
            skipped.append({"path": str(root), "reason": "sensitive_root"})
            continue
        files_seen = 0
        newest = 0.0
        suffixes: dict[str, int] = {}
        iterator = root.rglob("*") if root.is_dir() else iter([root])
        for item in iterator:
            if files_seen >= max_files:
                break
            if not item.is_file():
                continue
            if not can_capture_file_metadata(item, policy):
                skipped.append({"path": str(item), "reason": "sensitive_path"})
                continue
            try:
                stat = item.stat()
            except OSError:
                continue
            files_seen += 1
            newest = max(newest, stat.st_mtime)
            suffixes[item.suffix.lower() or "[none]"] = suffixes.get(item.suffix.lower() or "[none]", 0) + 1
        projects.append(
            {
                "path": str(root),
                "project": _project_key(root),
                "files_seen": files_seen,
                "newest_mtime": newest,
                "suffixes": dict(sorted(suffixes.items(), key=lambda pair: pair[1], reverse=True)[:12]),
                "content_read": False,
            }
        )
    return {"projects": projects, "skipped": skipped[:100], "content_read": False}


def resident_tick(
    paths: CevitaPaths,
    *,
    roots: list[str] | None = None,
    source: str = "resident",
    write_memory: bool = True,
    export_tree: bool = True,
) -> dict[str, Any]:
    store = CevitaStore(paths)
    store.init()
    policy = load_privacy_policy(paths)
    state = _load_state(paths)
    roots = roots or [os.getcwd()]
    metadata = scan_project_metadata(paths, roots, max_files=200)
    codex_activity = detect_codex_activity()
    local_compute = detect_local_compute_profile(paths, policy, state)
    codex_follow_enabled = bool(policy.get("codex_follow_consent")) and bool(policy.get("resident_enabled", True))
    now = utc_now()
    state["resident_core_version"] = __version__
    state["last_tick_at"] = now
    state["ticks"] = int(state.get("ticks", 0)) + 1
    state["last_projects"] = metadata["projects"]
    state["codex_follow_enabled"] = codex_follow_enabled
    state["last_codex_activity"] = codex_activity
    state["local_compute"] = local_compute
    state["privacy_mode"] = policy.get("mode")
    state["idle_gpu_learning"] = {
        "eligible": bool(local_compute.get("idle", {}).get("eligible")),
        "backend_active": bool(local_compute.get("gpu_backend_active")),
        "blocked_reasons": local_compute.get("idle", {}).get("blocked_reasons", []),
    }
    _save_state(paths, state)
    write_local_compute_report(paths, local_compute)

    memory_id = None
    if write_memory:
        active_projects = ", ".join(project["project"] for project in metadata["projects"]) or "none"
        codex_text = (
            "Codex running; follow-learning metadata enabled"
            if codex_follow_enabled and codex_activity["running"]
            else "Codex not followed or not running"
        )
        memory_id = store.add_memory(
            MemoryRecord(
                type="fact",
                project="resident",
                text=f"Cevita Resident tick: active project metadata={active_projects}; {codex_text}; token_free_local_compute=True; content_read=False; local_only=True.",
                source=source,
                confidence=0.78,
                metadata={
                    "projects": metadata["projects"],
                    "skipped_count": len(metadata["skipped"]),
                    "codex": codex_activity if codex_follow_enabled else {"running": codex_activity["running"], "follow_enabled": False, "content_read": False},
                    "local_compute": local_compute,
                    "content_read": False,
                },
            )
        )
    tree_path = None
    if export_tree:
        tree = export_memory_tree(paths)
        tree_path = tree["output_path"]
    mini_model: dict[str, Any]
    try:
        project_root = str(Path(roots[0]).expanduser()) if roots else None
        mini_payload = update_mini_model(
            paths,
            project="resident",
            project_root=project_root,
            reason="resident-tick",
            write_report=False,
            write_memory=False,
            local_compute_override=local_compute,
        )
        mini_model = {
            "ok": True,
            "version": mini_payload.get("version"),
            "rules": len(mini_payload.get("rules", [])),
            "model_path": mini_payload.get("outputs", {}).get("model"),
            "rules_path": mini_payload.get("outputs", {}).get("rules"),
            "truth_boundary": mini_payload.get("truth_boundary"),
        }
        state["mini_model"] = mini_model
        _save_state(paths, state)
    except Exception as exc:  # noqa: BLE001
        mini_model = {"ok": False, "error": str(exc)}
    idle_evolution: dict[str, Any] | None = None
    if bool(local_compute.get("idle", {}).get("eligible")) and _idle_gpu_cycle_due(state, local_compute):
        try:
            project_root = str(Path(roots[0]).expanduser()) if roots else None
            idle_evolution = run_idle_evolution_cycle(
                paths,
                project="resident",
                project_root=project_root,
                roots=roots,
                execute=True,
                force=True,
                learning_limit=1,
                write_report=True,
                local_compute_override=local_compute,
            )
            state["last_idle_gpu_cycle_at"] = utc_now()
            state["last_idle_evolution"] = {
                "ok": bool(idle_evolution.get("ok")),
                "mode": idle_evolution.get("mode"),
                "gpu_backend_active": bool(local_compute.get("gpu_backend_active")),
                "report_path": idle_evolution.get("report_path"),
            }
            _save_state(paths, state)
        except Exception as exc:  # noqa: BLE001
            idle_evolution = {"ok": False, "error": str(exc)}
    audit_id = store.write_audit(
        event="resident.tick",
        action="memory.add" if write_memory else "memory.search",
        target=str(paths.home),
        risk_level="L0",
        result="ok",
        reason="Resident metadata tick completed without content capture.",
        evidence=[str(paths.resident_state), str(tree_path or "")],
    )
    return {
        "ok": True,
        "checked_at": now,
        "state_file": str(paths.resident_state),
        "policy_file": str(paths.resident_policy),
        "memory_id": memory_id,
        "tree_path": tree_path,
        "metadata": metadata,
        "codex_follow_enabled": codex_follow_enabled,
        "codex_activity": codex_activity,
        "local_compute": local_compute,
        "mini_model": mini_model,
        "idle_evolution": idle_evolution,
        "privacy": privacy_status(paths),
        "audit_id": audit_id,
    }


def resident_status(paths: CevitaPaths) -> dict[str, Any]:
    state = _load_state(paths)
    return {
        "ok": True,
        "core_version": __version__,
        "state_core_version": state.get("resident_core_version"),
        "state_file": str(paths.resident_state),
        "state": state,
        "privacy": privacy_status(paths),
        "memory_tree": str(paths.memory_tree_file),
    }


def resident_run(paths: CevitaPaths, *, roots: list[str] | None = None, interval_seconds: int = 900, once: bool = False) -> None:
    interval_seconds = max(60, int(interval_seconds))
    while True:
        payload = resident_tick(paths, roots=roots, source="resident-run")
        print(json.dumps(payload, ensure_ascii=False), flush=True)
        if once:
            return
        time.sleep(interval_seconds)

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .asset_registry import search_software_assets
from .config import CevitaPaths
from .learning_vault import audit_learning_vault, process_learning_queue
from .life_kernel import audit_life_kernel
from .self_evolution import audit_self_evolution
from .store import MemoryRecord, CevitaStore


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        return payload if isinstance(payload, dict) else {}
    except json.JSONDecodeError:
        return {}


def _backlog_file(paths: CevitaPaths) -> Path:
    return paths.index / "evolution_backlog.jsonl"


def _read_backlog_keys(path: Path) -> set[str]:
    keys: set[str] = set()
    if not path.exists():
        return keys
    with path.open("r", encoding="utf-8-sig", errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            key = str(payload.get("key", ""))
            status = str(payload.get("status", "planned"))
            if key and status in {"planned", "ready", "blocked"}:
                keys.add(key)
    return keys


def _task_id(key: str) -> str:
    return f"evo-{hashlib.sha256(key.encode('utf-8')).hexdigest()[:12]}"


def _make_task(
    *,
    key: str,
    title: str,
    capability: str,
    priority: int,
    mode: str,
    reason: str,
    evidence: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "id": _task_id(key),
        "key": key,
        "title": title,
        "capability": capability,
        "priority": priority,
        "mode": mode,
        "status": "planned",
        "reason": reason,
        "evidence": evidence or [],
        "created_at": utc_now(),
    }


def _profile_exists(paths: CevitaPaths) -> bool:
    return (paths.index / "onboarding_profile.json").exists()


def _quality_ok(paths: CevitaPaths) -> bool:
    payload = _read_json(paths.quality_reports / "quality_gate_latest.json")
    return bool(payload.get("ok"))


def _self_check_ok(paths: CevitaPaths) -> bool:
    payload = _read_json(paths.reports / "self_check_latest.json")
    return bool(payload.get("ok"))


def _plan_tasks(
    paths: CevitaPaths,
    *,
    project: str,
    vault: dict[str, Any],
    self_evolution: dict[str, Any],
    life: dict[str, Any],
) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    pending = int(vault.get("queue_pending_count", vault.get("queue_count", 0)) or 0)
    if pending > 0:
        tasks.append(
            _make_task(
                key=f"{project}:process-learning-queue",
                title="Process pending learning queue into notes, memory and knowledge index",
                capability="self_learning_loop",
                priority=95,
                mode="auto_safe",
                reason=f"{pending} learning tasks are pending.",
                evidence=[str(paths.vault / "learning_queue.jsonl")],
            )
        )
    if not _profile_exists(paths):
        tasks.append(
            _make_task(
                key=f"{project}:owner-consented-onboarding",
                title="Ask owner to run consent-based onboarding import",
                capability="user_habit_model",
                priority=85,
                mode="owner_confirmed",
                reason="No local onboarding profile exists, so Cevita has weak user-specific habit memory.",
                evidence=[str(paths.index / "onboarding_profile.json")],
            )
        )
    if not _quality_ok(paths):
        tasks.append(
            _make_task(
                key=f"{project}:repair-quality-gate",
                title="Repair or rerun latest delivery quality-gate evidence",
                capability="content_self_check",
                priority=82,
                mode="auto_safe",
                reason="Latest quality-gate evidence is missing or failing.",
                evidence=[str(paths.quality_reports / "quality_gate_latest.json")],
            )
        )
    if not _self_check_ok(paths):
        tasks.append(
            _make_task(
                key=f"{project}:repair-self-check",
                title="Run self-check and repair failed runtime layers",
                capability="four_layer_enforcement",
                priority=80,
                mode="auto_safe",
                reason="Latest self-check evidence is missing or failing.",
                evidence=[str(paths.reports / "self_check_latest.json")],
            )
        )
    if int(self_evolution.get("score", 0) or 0) < 95:
        tasks.append(
            _make_task(
                key=f"{project}:promote-corrections",
                title="Promote recent corrections into stronger rules, scripts or gates",
                capability="self_purification",
                priority=78,
                mode="assisted",
                reason=f"Self-evolution score is {self_evolution.get('score')}.",
                evidence=[str(self_evolution.get("latest_report_path", ""))],
            )
        )
    asset_payload = search_software_assets(paths, query="", limit=200)
    active_count = sum(1 for item in asset_payload.get("results", []) if item.get("status") == "active")
    if active_count == 0:
        tasks.append(
            _make_task(
                key=f"{project}:scan-software-assets",
                title="Scan software asset memory so Cevita remembers local tools",
                capability="software_asset_memory",
                priority=65,
                mode="auto_safe",
                reason="No active software assets are registered.",
                evidence=[str(paths.software_assets)],
            )
        )
    if int(life.get("health", {}).get("score", 0) or 0) < 90:
        tasks.append(
            _make_task(
                key=f"{project}:life-kernel-repair",
                title="Run Life Kernel repair cycle before important delivery",
                capability="life_kernel",
                priority=88,
                mode="auto_safe",
                reason=f"Life Kernel health is {life.get('health', {}).get('score')}.",
                evidence=[str(paths.life_state)],
            )
        )
    if not tasks:
        tasks.append(
            _make_task(
                key=f"{project}:next-capability-frontier",
                title="Select and implement the next verified Cevita capability upgrade",
                capability="self_evolution_roadmap",
                priority=50,
                mode="assisted",
                reason=(
                    "Core health, learning queue and quality evidence are currently green; "
                    "the next cycle should advance a new verified capability instead of idling."
                ),
                evidence=[str(paths.index / "evolution_backlog.jsonl")],
            )
        )
    return sorted(tasks, key=lambda item: int(item.get("priority", 0)), reverse=True)


def _append_new_backlog_tasks(paths: CevitaPaths, tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    backlog = _backlog_file(paths)
    existing = _read_backlog_keys(backlog)
    appended: list[dict[str, Any]] = []
    backlog.parent.mkdir(parents=True, exist_ok=True)
    with backlog.open("a", encoding="utf-8", newline="\n") as handle:
        for task in tasks:
            if task["key"] in existing:
                continue
            handle.write(json.dumps(task, ensure_ascii=False) + "\n")
            existing.add(task["key"])
            appended.append(task)
    return appended


def run_evolution_cycle(
    paths: CevitaPaths,
    *,
    project: str = "cevita",
    execute: bool = False,
    learning_limit: int = 3,
    write_report: bool = True,
) -> dict[str, Any]:
    """Run one bounded Cevita self-evolution cycle.

    This cycle is deliberately constrained. It reads Cevita's own runtime
    evidence, writes a backlog, and may execute only safe local steps such as
    processing already-approved learning queue items. It does not scan private
    files, browse the web, modify OS settings, or claim base-model evolution.
    """

    store = CevitaStore(paths)
    store.init()
    vault = audit_learning_vault(paths)
    self_evolution = audit_self_evolution(paths, write_report=write_report)
    life = audit_life_kernel(paths, event="evolution-cycle", outcome="ok", task=project, write_report=write_report)
    planned_tasks = _plan_tasks(paths, project=project, vault=vault, self_evolution=self_evolution, life=life)
    appended_tasks = _append_new_backlog_tasks(paths, planned_tasks)

    executed: list[dict[str, Any]] = []
    pending = int(vault.get("queue_pending_count", vault.get("queue_count", 0)) or 0)
    if execute and pending > 0:
        processed = process_learning_queue(
            paths,
            store,
            project=project,
            limit=max(1, int(learning_limit)),
            dry_run=False,
        )
        executed.append(
            {
                "action": "process_learning_queue",
                "ok": bool(processed.get("ok")),
                "processed_count": processed.get("processed_count", 0),
                "pending_after": processed.get("pending_after"),
                "knowledge_index_file": processed.get("knowledge_index_file"),
            }
        )
        vault = audit_learning_vault(paths)

    status = {
        "ok": True,
        "checked_at": utc_now(),
        "project": project,
        "mode": "executed_safe_steps" if executed else "planned_only",
        "execute": execute,
        "truth_boundary": (
            "Cevita self-evolution cycle updates local memory, backlog, quality evidence and learning-vault state. "
            "It does not alter base model weights or run uncontrolled background scanning."
        ),
        "vault": {
            "queue_total": vault.get("queue_count", 0),
            "queue_pending": vault.get("queue_pending_count", 0),
            "queue_processed": vault.get("queue_processed_count", 0),
            "knowledge_index_count": vault.get("knowledge_index_count", 0),
        },
        "self_evolution": {
            "score": self_evolution.get("score"),
            "mode": self_evolution.get("mode"),
            "ok": self_evolution.get("ok"),
        },
        "life": {
            "health": life.get("health", {}).get("score"),
            "emotion": life.get("emotion_state", {}).get("dominant"),
            "learning_debt": life.get("survival_pressure", {}).get("learning_debt"),
        },
        "planned_count": len(planned_tasks),
        "new_backlog_count": len(appended_tasks),
        "planned_tasks": planned_tasks,
        "new_backlog_tasks": appended_tasks,
        "executed": executed,
        "backlog_file": str(_backlog_file(paths)),
    }

    if write_report:
        report_dir = paths.reports / "evolution_cycle"
        report_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        report_path = report_dir / f"evolution_cycle_{stamp}.json"
        latest = report_dir / "evolution_cycle_latest.json"
        text = json.dumps(status, ensure_ascii=False, indent=2)
        report_path.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        latest.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        status["report_path"] = str(report_path)
        status["latest_report_path"] = str(latest)

    memory_id = store.add_memory(
        MemoryRecord(
            type="fact",
            project="cevita",
            text=(
                f"Cevita evolution cycle ran for project={project}; mode={status['mode']}; "
                f"planned={len(planned_tasks)}; new_backlog={len(appended_tasks)}; "
                f"executed={len(executed)}; learning_pending={status['vault']['queue_pending']}."
            ),
            source="evolution-cycle",
            confidence=0.84,
            metadata={
                "backlog_file": str(_backlog_file(paths)),
                "report_path": status.get("report_path"),
                "execute": execute,
            },
        )
    )
    audit_id = store.write_audit(
        event="evolution_cycle.run",
        action="system.self_repair",
        target=str(_backlog_file(paths)),
        risk_level="L1" if not execute else "L2",
        result="ok",
        reason="bounded Cevita self-evolution cycle completed",
        evidence=[memory_id, str(_backlog_file(paths)), status.get("report_path", "")],
    )
    status["memory_id"] = memory_id
    status["audit_id"] = audit_id
    return status

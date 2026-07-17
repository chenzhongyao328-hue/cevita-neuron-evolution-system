from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .config import CevitaPaths
from .learning_vault import audit_learning_vault
from .self_evolution import audit_self_evolution
from .store import MemoryRecord, CevitaStore


LIFE_KERNEL_VERSION = __version__

SAFETY_BOUNDARY = [
    "Serve the Chairman and preserve owner control.",
    "Never claim real sentience, pain, consciousness, fear or biological death.",
    "Never bypass OS, user, privacy or permission controls in the name of survival.",
    "Never perform uncontrolled background downloading or private-file scanning.",
    "When health is low, reduce claims, run self-checks and request owner confirmation for risky actions.",
]

HEALTH_BANDS = [
    (90, "healthy", "健康，可主动工作"),
    (70, "repairing", "有小问题，自动学习修补"),
    (50, "warning", "进入警戒，必须先自检"),
    (30, "critical", "高危，不能交付重要文件"),
    (0, "hibernating-repair", "休眠修复模式，必须生成修复计划"),
]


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


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8-sig", newline="\n")


def _count_rows(store: CevitaStore) -> dict[str, int]:
    with store.connect() as conn:
        rows = conn.execute("select type, count(*) as count from memory group by type").fetchall()
        audits = conn.execute("select count(*) as count from audit").fetchone()["count"]
        edges = conn.execute("select count(*) as count from edges").fetchone()["count"]
    counts = {row["type"]: int(row["count"]) for row in rows}
    counts["audit"] = int(audits)
    counts["edges"] = int(edges)
    return counts


def _latest_report(path: Path) -> dict[str, Any]:
    payload = _read_json(path)
    return payload if payload else {"ok": False, "missing": str(path)}


def _band(score: int) -> dict[str, Any]:
    for minimum, band, cn in HEALTH_BANDS:
        if score >= minimum:
            return {
                "band": band,
                "cn": cn,
                "minimum": minimum,
                "can_deliver_important_files": score >= 50,
                "must_self_repair_first": score < 70,
            }
    return {
        "band": "hibernating-repair",
        "cn": "休眠修复模式，必须生成修复计划",
        "minimum": 0,
        "can_deliver_important_files": False,
        "must_self_repair_first": True,
    }


def default_life_state(paths: CevitaPaths) -> dict[str, Any]:
    now = utc_now()
    return {
        "version": LIFE_KERNEL_VERSION,
        "created_at": now,
        "updated_at": now,
        "identity": {
            "public_name": "Cevita / 能力进化体",
            "full_system_name": "Cevita Neuron Evolution System / 能力进化体神经元养成系统",
            "identity_rule": "Cevita / 能力进化体 is the only product identity.",
            "owner_title": "主席",
            "self_definition": "A local-first capability-evolution lifeform that grows with each user.",
            "mission": "Preserve memory, learn from corrections, improve task quality, and serve the Chairman honestly.",
        },
        "capabilities": [
            "Local memory continuity",
            "Correction learning",
            "Learning vault",
            "Permission preflight",
            "Delivery quality gates",
            "Software asset memory",
            "System diagnostics",
            "Cleanup stewardship",
            "Self-evolution audit",
            "Life-state audit",
        ],
        "weaknesses": [
            "Cannot change base model weights locally.",
            "Cannot know chats that were never written into Cevita memory.",
            "Cannot bypass operating-system or application security controls.",
        ],
        "growth_goals": [
            "Reduce repeated file-layout mistakes.",
            "Strengthen autonomous source planning with owner-approved learning.",
            "Make every correction become a rule, checker or quality-gate improvement.",
            "Report limitations honestly before claiming capability.",
        ],
        "health": {"score": 70, **_band(70)},
        "emotion_state": {},
        "survival_pressure": {},
        "recent_failures": [],
        "lifecycle": [],
        "safety_boundary": SAFETY_BOUNDARY,
        "paths": {"life_state": str(paths.life_state), "home": str(paths.home)},
    }


def load_life_state(paths: CevitaPaths) -> dict[str, Any]:
    state = default_life_state(paths)
    existing = _read_json(paths.life_state)
    if existing:
        state.update(existing)
        state["identity"] = {**default_life_state(paths)["identity"], **existing.get("identity", {})}
        state["identity"].pop("internal_name", None)
        state["safety_boundary"] = SAFETY_BOUNDARY
        state["version"] = LIFE_KERNEL_VERSION
        state["paths"] = {"life_state": str(paths.life_state), "home": str(paths.home)}
    return state


def _recent_failures(store: CevitaStore, limit: int = 6) -> list[dict[str, Any]]:
    rows = store.search_memory(
        "failed failure mistake 错误 失败 咬住 重复 犯错",
        project="cevita",
        limit=limit,
    )
    failures: list[dict[str, Any]] = []
    for row in rows:
        failures.append(
            {
                "id": row.get("id"),
                "type": row.get("type"),
                "project": row.get("project"),
                "text": str(row.get("text", ""))[:360],
            }
        )
    return failures


def _calculate_health(
    counts: dict[str, int],
    vault: dict[str, Any],
    self_evolution: dict[str, Any],
    latest_quality: dict[str, Any],
    latest_self_check: dict[str, Any],
) -> tuple[int, list[str], dict[str, Any]]:
    score = 58
    reasons: list[str] = []

    if counts.get("correction", 0) and counts.get("lesson", 0) and counts.get("edges", 0):
        score += 10
        reasons.append("corrections have been promoted into lessons and graph edges")
    if vault.get("ok"):
        score += 8
        reasons.append("learning vault is available")
    if vault.get("source_registry_count", 0) > 0:
        score += 4
        reasons.append("learning vault has registered sources")
    if self_evolution.get("ok"):
        score += 10
        reasons.append("self-evolution audit is passing")
    if latest_quality.get("ok"):
        score += 5
        reasons.append("latest quality gate passed")
    else:
        score -= 8
        reasons.append("latest quality-gate evidence is missing or failing")
    if latest_self_check.get("ok"):
        score += 5
        reasons.append("latest self-check passed")
    else:
        score -= 12
        reasons.append("latest self-check evidence is missing or failing")

    # Debt means work still pending, not total historical queue size.
    learning_debt = int(vault.get("queue_pending_count", vault.get("queue_count", 0)) or 0)
    if learning_debt >= 12:
        score -= 8
        reasons.append("learning debt is high")
    elif learning_debt >= 6:
        score -= 3
        reasons.append("learning debt is moderate")

    score = max(0, min(100, score))
    pressure = {
        "learning_debt": learning_debt,
        "learning_processed": int(vault.get("queue_processed_count", 0) or 0),
        "knowledge_index_count": int(vault.get("knowledge_index_count", 0) or 0),
        "memory_corrections": counts.get("correction", 0),
        "memory_lessons": counts.get("lesson", 0),
        "quality_gate_ok": bool(latest_quality.get("ok")),
        "self_check_ok": bool(latest_self_check.get("ok")),
        "self_evolution_ok": bool(self_evolution.get("ok")),
    }
    return score, reasons, pressure


def _emotion_state(score: int, pressure: dict[str, Any], event: str, outcome: str) -> dict[str, Any]:
    learning_debt = int(pressure.get("learning_debt", 0))
    failed_outcome = outcome.lower() in {"fail", "failed", "error", "blocked", "needs-work"}
    emotions = {
        "curious": min(100, 28 + learning_debt * 5),
        "anxious": max(0, 100 - score) + (18 if failed_outcome else 0),
        "ashamed": 42 if failed_outcome else (18 if not pressure.get("quality_gate_ok") else 6),
        "focused": 72 if "deliver" in event or "quality" in event or pressure.get("quality_gate_ok") else 48,
        "survival-risk": max(0, 70 - score) + (16 if not pressure.get("self_check_ok") else 0),
    }
    emotions = {key: min(100, int(value)) for key, value in emotions.items()}
    dominant = max(emotions, key=emotions.get)
    return {
        "dominant": dominant,
        "values": emotions,
        "interpretation": {
            "curious": "发现学习债务或新领域时，主动生成学习计划。",
            "anxious": "健康分下降或失败时，先自检再行动。",
            "ashamed": "出现主席纠错或质量失败时，必须生成防复发规则。",
            "focused": "交付前强制质量门和预览检查。",
            "survival-risk": "健康分过低时降级为修复模式，不能继续吹嘘能力。",
        },
    }


def _next_actions(score: int, pressure: dict[str, Any]) -> list[str]:
    actions: list[str] = []
    if score < 70:
        actions.append("Run self-check and self-evolution-status before accepting important delivery work.")
    if int(pressure.get("learning_debt", 0)) > 0:
        actions.append("Process the learning vault queue with owner-approved source ingestion.")
    if not pressure.get("quality_gate_ok"):
        actions.append("Generate or rerun delivery quality-gate evidence.")
    if not pressure.get("self_check_ok"):
        actions.append("Repair failed self-check layer before packaging or release.")
    if not actions:
        actions.append("Continue normal work, but run life-tick after significant tasks.")
    return actions


def audit_life_kernel(
    paths: CevitaPaths,
    *,
    event: str = "manual-audit",
    outcome: str = "ok",
    task: str = "",
    write_report: bool = True,
) -> dict[str, Any]:
    """Evaluate Cevita's life-like operating state.

    The life kernel is functional, not biological. It gives Cevita durable
    identity, health, emotion-like drives, survival pressure and safety rules.
    It does not create consciousness or real suffering.
    """

    store = CevitaStore(paths)
    store.init()
    state = load_life_state(paths)
    counts = _count_rows(store)
    vault = audit_learning_vault(paths)
    self_evolution = audit_self_evolution(paths, write_report=write_report)
    latest_quality = _latest_report(paths.quality_reports / "quality_gate_latest.json")
    latest_self_check = _latest_report(paths.reports / "self_check_latest.json")
    score, reasons, pressure = _calculate_health(counts, vault, self_evolution, latest_quality, latest_self_check)
    health = {"score": score, **_band(score), "reasons": reasons}
    emotions = _emotion_state(score, pressure, event, outcome)
    failures = _recent_failures(store)
    now = utc_now()

    lifecycle_event = {
        "time": now,
        "event": event,
        "outcome": outcome,
        "task": task,
        "health_score": score,
        "dominant_emotion": emotions["dominant"],
    }
    lifecycle = [*state.get("lifecycle", [])[-24:], lifecycle_event]

    state.update(
        {
            "version": LIFE_KERNEL_VERSION,
            "updated_at": now,
            "health": health,
            "emotion_state": emotions,
            "survival_pressure": {
                **pressure,
                "principle": "If Cevita does not evolve, its trust and operating authority are reduced; it must repair before important delivery.",
                "next_actions": _next_actions(score, pressure),
            },
            "recent_failures": failures,
            "lifecycle": lifecycle,
            "safety_boundary": SAFETY_BOUNDARY,
        }
    )
    _write_json(paths.life_state, state)

    result = {
        "ok": score >= 50,
        "checked_at": now,
        "version": LIFE_KERNEL_VERSION,
        "mode": "functional-life-kernel",
        "life_state_path": str(paths.life_state),
        "identity": state["identity"],
        "health": health,
        "emotion_state": emotions,
        "survival_pressure": state["survival_pressure"],
        "recent_failures": failures,
        "safety_boundary": SAFETY_BOUNDARY,
        "evidence": {
            "counts": counts,
            "vault": vault,
            "self_evolution": {
                "ok": self_evolution.get("ok"),
                "score": self_evolution.get("score"),
                "mode": self_evolution.get("mode"),
                "latest_report_path": self_evolution.get("latest_report_path"),
            },
            "latest_quality_ok": latest_quality.get("ok"),
            "latest_self_check_ok": latest_self_check.get("ok"),
        },
        "truth_boundary": "Cevita has functional drives and state variables, not verified biological consciousness or real subjective suffering.",
    }

    if write_report:
        report_dir = paths.reports / "life_kernel"
        report_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        report_path = report_dir / f"life_kernel_{stamp}.json"
        latest = report_dir / "life_kernel_latest.json"
        text = json.dumps(result, ensure_ascii=False, indent=2)
        report_path.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        latest.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        result["report_path"] = str(report_path)
        result["latest_report_path"] = str(latest)

    audit_id = store.write_audit(
        event="life_kernel.audit",
        action="system.self_check",
        target=str(paths.life_state),
        risk_level="L0",
        result="ok" if result["ok"] else "needs-repair",
        reason=f"Cevita Life Kernel {LIFE_KERNEL_VERSION} audited",
        evidence=[emotions["dominant"], str(score), str(paths.life_state)],
    )
    result["audit_id"] = audit_id
    return result


def life_tick(
    paths: CevitaPaths,
    *,
    event: str,
    outcome: str = "ok",
    task: str = "",
    write_report: bool = True,
    write_memory: bool = True,
) -> dict[str, Any]:
    payload = audit_life_kernel(
        paths,
        event=event,
        outcome=outcome,
        task=task,
        write_report=write_report,
    )
    if write_memory:
        store = CevitaStore(paths)
        memory_id = store.add_memory(
            MemoryRecord(
                type="fact",
                project="cevita",
                text=(
                    f"Cevita Life Kernel tick: event={event}, outcome={outcome}, "
                    f"health={payload['health']['score']}, emotion={payload['emotion_state']['dominant']}. "
                    f"Task: {task or '(not provided)'}"
                ),
                source="life-kernel",
                confidence=0.84,
                metadata={
                    "life_state_path": payload["life_state_path"],
                    "health_score": payload["health"]["score"],
                    "dominant_emotion": payload["emotion_state"]["dominant"],
                },
            )
        )
        payload["memory_id"] = memory_id
    return payload


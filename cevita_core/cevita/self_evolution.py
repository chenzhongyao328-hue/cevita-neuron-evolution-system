from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import CevitaPaths
from .learning_vault import audit_learning_vault
from .store import CevitaStore


SELF_EVOLUTION_REQUIRED_TERMS = [
    "self-evolution",
    "self-purification",
    "promote repeated mistakes into hard rules",
    "quality gates",
    "learning vault",
]


def _count_rows(store: CevitaStore) -> dict[str, int]:
    with store.connect() as conn:
        rows = conn.execute("select type, count(*) as count from memory group by type").fetchall()
        audits = conn.execute("select count(*) as count from audit").fetchone()["count"]
        edges = conn.execute("select count(*) as count from edges").fetchone()["count"]
    counts = {row["type"]: int(row["count"]) for row in rows}
    counts["audit"] = int(audits)
    counts["edges"] = int(edges)
    return counts


def _file_exists(path: Path) -> bool:
    return path.exists() and path.is_file() and path.stat().st_size > 0


def audit_self_evolution(paths: CevitaPaths, *, write_report: bool = True) -> dict[str, Any]:
    """Report how real Cevita's self-evolution loop is on this machine.

    This deliberately distinguishes assisted learning from true autonomous
    model-weight evolution. Cevita can harden local memory, rules, vaults and
    quality gates; it cannot silently change the base AI model weights.
    """

    store = CevitaStore(paths)
    store.init()
    counts = _count_rows(store)
    vault = audit_learning_vault(paths)
    kernel_text = paths.global_kernel.read_text(encoding="utf-8-sig", errors="replace") if paths.global_kernel.exists() else ""
    rules_text = paths.operating_rules.read_text(encoding="utf-8-sig", errors="replace") if paths.operating_rules.exists() else ""
    latest_quality = paths.quality_reports / "quality_gate_latest.json"
    latest_self_check = paths.reports / "self_check_latest.json"

    checks = [
        {
            "name": "corrections_to_lessons",
            "ok": counts.get("correction", 0) > 0 and counts.get("lesson", 0) > 0 and counts.get("edges", 0) > 0,
            "detail": "Corrections, lessons and promotion graph edges exist.",
        },
        {
            "name": "learning_vault_ready",
            "ok": bool(vault.get("ok")) and vault.get("queue_count", 0) >= 0,
            "detail": "Learning vault exists for approved source plans and notes.",
        },
        {
            "name": "market_benchmarking_ready",
            "ok": bool(vault.get("market_benchmarking_track")) and int(vault.get("official_benchmark_source_count", 0) or 0) >= 6,
            "detail": "Cevita has a competitive benchmarking neuron track with official reference sources.",
        },
        {
            "name": "quality_gate_evidence",
            "ok": _file_exists(latest_quality),
            "detail": "Latest quality-gate evidence exists.",
            "path": str(latest_quality),
        },
        {
            "name": "self_check_evidence",
            "ok": _file_exists(latest_self_check),
            "detail": "Latest self-check evidence exists.",
            "path": str(latest_self_check),
        },
        {
            "name": "kernel_contains_self_evolution",
            "ok": "Self-evolution/self-purification" in kernel_text,
            "detail": "Global kernel defines self-evolution/self-purification as an executable loop.",
        },
        {
            "name": "rules_contain_all_file_layout_gate",
            "ok": "all-file layout rules" in rules_text or "Word, Excel, PPT, PDF" in rules_text,
            "detail": "Operating rules include Chairman all-file table/layout hard gate.",
        },
    ]

    passed = sum(1 for item in checks if item["ok"])
    score = round(passed / len(checks) * 100)
    mode = "assisted"
    if score >= 85 and int(vault.get("knowledge_index_count", 0) or 0) > 0:
        mode = "semi-automatic"
    if score >= 95 and vault.get("source_registry_count", 0) > 0 and counts.get("audit", 0) >= 10:
        mode = "evidence-backed semi-automatic"

    result = {
        "ok": score >= 70,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": mode,
        "score": score,
        "explanation": (
            "Cevita can evolve local memory, rules, quality gates, learning vaults and workflow behavior. "
            "It cannot silently modify the base AI model weights; true self-evolution requires logged evidence."
        ),
        "counts": counts,
        "vault": vault,
        "checks": checks,
    }

    if write_report:
        report_dir = paths.reports / "self_evolution"
        report_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        report_path = report_dir / f"self_evolution_{stamp}.json"
        latest = report_dir / "self_evolution_latest.json"
        text = json.dumps(result, ensure_ascii=False, indent=2)
        report_path.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        latest.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        result["report_path"] = str(report_path)
        result["latest_report_path"] = str(latest)

    store.write_audit(
        event="self_evolution.audit",
        action="system.self_check",
        target=str(paths.home),
        risk_level="L0",
        result="ok" if result["ok"] else "needs-work",
        reason="Cevita self-evolution/self-purification loop audited",
        evidence=[item["name"] for item in checks if not item["ok"]],
    )
    return result


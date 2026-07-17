from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import CevitaPaths
from .learning import learn_correction
from .store import CevitaStore, MemoryRecord


DISCOVERY_SOURCES = [
    "quality_gate_latest.json",
    "self_check_latest.json",
    "system_diagnostics",
    "chairman_correction",
    "test_failure",
    "deployment_report",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _problem_file(paths: CevitaPaths) -> Path:
    return paths.memory / "problem_loop.jsonl"


def _report_dir(paths: CevitaPaths) -> Path:
    return paths.reports / "problem_loop"


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8-sig"))
        return loaded if isinstance(loaded, dict) else {}
    except Exception:
        return {}


def _read_problem_rows(paths: CevitaPaths) -> list[dict[str, Any]]:
    path = _problem_file(paths)
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            item = json.loads(line)
            if isinstance(item, dict):
                rows.append(item)
        except json.JSONDecodeError:
            continue
    return rows


def _write_problem_rows(paths: CevitaPaths, rows: list[dict[str, Any]]) -> None:
    path = _problem_file(paths)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    path.write_text(text + ("\n" if text else ""), encoding="utf-8-sig", newline="\n")


def _append_problem_row(paths: CevitaPaths, row: dict[str, Any]) -> None:
    CevitaStore.append_jsonl(_problem_file(paths), row)


def _count_rows(store: CevitaStore) -> dict[str, int]:
    with store.connect() as conn:
        rows = conn.execute("select type, count(*) as count from memory group by type").fetchall()
        audits = conn.execute("select count(*) as count from audit").fetchone()["count"]
        edges = conn.execute("select count(*) as count from edges").fetchone()["count"]
    counts = {str(row["type"]): int(row["count"]) for row in rows}
    counts["audit"] = int(audits)
    counts["edges"] = int(edges)
    return counts


def _discovery_evidence(paths: CevitaPaths) -> dict[str, Any]:
    latest_quality = paths.quality_reports / "quality_gate_latest.json"
    latest_self_check = paths.reports / "self_check_latest.json"
    diagnostics_latest = paths.reports / "system_diagnostics"
    quality = _read_json(latest_quality)
    self_check = _read_json(latest_self_check)
    diagnostics_files = sorted(diagnostics_latest.glob("system_noise_*.json")) if diagnostics_latest.exists() else []
    return {
        "quality_gate_latest": str(latest_quality) if latest_quality.exists() else "",
        "quality_gate_ok": bool(quality.get("ok")) if quality else None,
        "self_check_latest": str(latest_self_check) if latest_self_check.exists() else "",
        "self_check_ok": bool(self_check.get("ok")) if self_check else None,
        "system_diagnostics_count": len(diagnostics_files),
        "sources_supported": DISCOVERY_SOURCES,
    }


def record_problem(
    paths: CevitaPaths,
    *,
    project: str = "cevita",
    title: str,
    detail: str,
    source: str = "manual",
    severity: str = "medium",
    evidence: list[str] | None = None,
    expected_rule: str = "",
) -> dict[str, Any]:
    store = CevitaStore(paths)
    store.init()
    now = utc_now()
    problem_id = f"problem-{uuid.uuid4().hex[:12]}"
    row = {
        "problem_id": problem_id,
        "project": project,
        "title": title.strip(),
        "detail": detail.strip(),
        "source": source.strip() or "manual",
        "severity": severity.strip() or "medium",
        "evidence": evidence or [],
        "expected_rule": expected_rule.strip(),
        "status": "recorded",
        "created_at": now,
        "updated_at": now,
        "correction_id": "",
        "lesson_id": "",
        "edge_id": "",
        "verification": {},
    }
    _append_problem_row(paths, row)
    memory_id = store.add_memory(
        MemoryRecord(
            type="correction",
            project=project,
            text=(
                f"Problem loop recorded: {title.strip()}\n"
                f"Detail: {detail.strip()}\n"
                f"Expected rule: {expected_rule.strip()}"
            ),
            source=f"problem-loop:{source.strip() or 'manual'}",
            confidence=0.88,
            metadata={"problem_id": problem_id, "severity": severity, "evidence": evidence or []},
        )
    )
    audit_id = store.write_audit(
        event="problem_loop.record",
        action="problem.record",
        target=problem_id,
        risk_level="L0",
        result="ok",
        reason="Problem recorded into Cevita problem loop ledger.",
        evidence=evidence or [],
    )
    row["memory_id"] = memory_id
    row["audit_id"] = audit_id
    rows = _read_problem_rows(paths)
    for item in reversed(rows):
        if item.get("problem_id") == problem_id:
            item.update({"memory_id": memory_id, "audit_id": audit_id})
            break
    _write_problem_rows(paths, rows)
    return {"ok": True, "problem": row, "problem_loop_file": str(_problem_file(paths))}


def promote_problem(
    paths: CevitaPaths,
    *,
    problem_id: str,
    chairman_correction: str,
    new_rule: str,
    project: str = "cevita",
    gate: str = "",
) -> dict[str, Any]:
    rows = _read_problem_rows(paths)
    target = next((row for row in rows if row.get("problem_id") == problem_id), None)
    if not target:
        return {"ok": False, "reason": "problem_not_found", "problem_id": problem_id}
    title = str(target.get("title", "problem"))
    detail = str(target.get("detail", ""))
    store = CevitaStore(paths)
    learned = learn_correction(
        store,
        project=project or str(target.get("project", "cevita")),
        problem=f"{title}: {detail}",
        chairman_correction=chairman_correction,
        new_rule=new_rule,
        source="problem-loop-promotion",
    )
    now = utc_now()
    target.update(
        {
            "status": "promoted",
            "updated_at": now,
            "chairman_correction": chairman_correction,
            "promoted_rule": new_rule,
            "gate": gate,
            "correction_id": learned["correction_id"],
            "lesson_id": learned["lesson_id"],
            "edge_id": learned["edge_id"],
        }
    )
    _write_problem_rows(paths, rows)
    audit_id = store.write_audit(
        event="problem_loop.promote",
        action="problem.promote",
        target=problem_id,
        risk_level="L0",
        result="ok",
        reason="Problem promoted into correction memory, lesson and rule.",
        evidence=[learned["correction_id"], learned["lesson_id"], gate],
    )
    return {"ok": True, "problem": target, "learned": learned, "audit_id": audit_id}


def verify_problem(
    paths: CevitaPaths,
    *,
    problem_id: str,
    passed: bool,
    method: str,
    evidence: list[str] | None = None,
    notes: str = "",
) -> dict[str, Any]:
    rows = _read_problem_rows(paths)
    target = next((row for row in rows if row.get("problem_id") == problem_id), None)
    if not target:
        return {"ok": False, "reason": "problem_not_found", "problem_id": problem_id}
    now = utc_now()
    target["verification"] = {
        "passed": bool(passed),
        "method": method,
        "evidence": evidence or [],
        "notes": notes,
        "verified_at": now,
    }
    target["status"] = "verified" if passed else "reopened"
    target["updated_at"] = now
    _write_problem_rows(paths, rows)
    audit_id = CevitaStore(paths).write_audit(
        event="problem_loop.verify",
        action="problem.verify",
        target=problem_id,
        risk_level="L0",
        result="ok" if passed else "needs-work",
        reason="Problem recurrence check completed.",
        evidence=evidence or [],
    )
    return {"ok": True, "problem": target, "audit_id": audit_id}


def problem_loop_status(
    paths: CevitaPaths,
    *,
    project: str = "cevita",
    write_report: bool = True,
) -> dict[str, Any]:
    store = CevitaStore(paths)
    store.init()
    counts = _count_rows(store)
    rows = [row for row in _read_problem_rows(paths) if not project or row.get("project") in {project, "global"}]
    recorded = len(rows)
    promoted = sum(1 for row in rows if row.get("status") in {"promoted", "verified"})
    verified = sum(1 for row in rows if row.get("status") == "verified" and row.get("verification", {}).get("passed") is True)
    reopened = sum(1 for row in rows if row.get("status") == "reopened")
    discovery = _discovery_evidence(paths)

    discovery_checks = [
        bool(discovery.get("quality_gate_latest")),
        bool(discovery.get("self_check_latest")),
        int(discovery.get("system_diagnostics_count", 0) or 0) > 0,
        counts.get("audit", 0) > 0,
    ]
    memory_checks = [
        counts.get("correction", 0) > 0,
        counts.get("lesson", 0) > 0,
        counts.get("edges", 0) > 0,
        recorded > 0,
    ]
    correction_checks = [
        promoted > 0,
        verified > 0,
        counts.get("audit", 0) >= 5,
        reopened == 0,
    ]

    def pct(items: list[bool]) -> int:
        return round(sum(1 for item in items if item) / len(items) * 100) if items else 0

    scores = {
        "discover_problems": pct(discovery_checks),
        "remember_problems": pct(memory_checks),
        "correct_problems": pct(correction_checks),
    }
    overall = round(sum(scores.values()) / 3)
    result = {
        "ok": overall >= 70,
        "checked_at": utc_now(),
        "project": project,
        "overall_percent": overall,
        "scores": scores,
        "problem_counts": {
            "recorded": recorded,
            "promoted": promoted,
            "verified": verified,
            "reopened": reopened,
        },
        "current_package_estimate": {
            "discover_problems": scores["discover_problems"],
            "remember_problems": scores["remember_problems"],
            "correct_problems": scores["correct_problems"],
            "overall": overall,
            "basis": "measured from local reports, memory rows, problem-loop ledger and verification evidence",
        },
        "old_package_estimate_before_problem_loop": {
            "discover_problems": 45,
            "remember_problems": 65,
            "correct_problems": 35,
            "overall": 48,
            "basis": "previous package had quality gates, correction memory and self-evolution audit, but no dedicated problem ledger and recurrence verification loop",
        },
        "evidence": {
            "discovery": discovery,
            "memory_counts": counts,
            "problem_loop_file": str(_problem_file(paths)),
        },
        "next_required_evolution": [
            "project-specific scanners that read deployment logs, tests, screenshots and generated-file reports",
            "automatic problem clustering so repeated mistakes become one stronger rule",
            "recurrence tests that must pass before Cevita claims the problem is fixed",
        ],
    }
    if write_report:
        report_dir = _report_dir(paths)
        report_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        report_path = report_dir / f"problem_loop_{stamp}.json"
        latest = report_dir / "problem_loop_latest.json"
        text = json.dumps(result, ensure_ascii=False, indent=2)
        report_path.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        latest.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        result["report_path"] = str(report_path)
        result["latest_report_path"] = str(latest)
    audit_id = store.write_audit(
        event="problem_loop.status",
        action="problem.status",
        target=str(paths.home),
        risk_level="L0",
        result="ok" if result["ok"] else "needs-work",
        reason="Cevita discover-remember-correct problem loop audited.",
        evidence=[str(_problem_file(paths))],
    )
    result["audit_id"] = audit_id
    return result

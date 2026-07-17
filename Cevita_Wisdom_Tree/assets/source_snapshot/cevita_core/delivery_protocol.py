from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import CevitaPaths
from .store import CevitaStore


DELIVERY_EVIDENCE_PROTOCOL_VERSION = "2026-07-06"

REQUIRED_DELIVERY_EVIDENCE = [
    {
        "id": "startup_context",
        "title": "Cevita startup context loaded",
        "required_for": ["substantial-task"],
        "evidence": ["startup_context_mcp.md", "startup CLI output", "current hard rules read"],
    },
    {
        "id": "permission_preflight",
        "title": "Permission preflight passed or blocker reported",
        "required_for": ["file", "desktop", "browser", "install", "system", "package"],
        "evidence": ["permission-preflight JSON", "risk level", "unlock path"],
    },
    {
        "id": "build_or_syntax_check",
        "title": "Current source tree build, syntax or compile check passed",
        "required_for": ["code", "package", "installer", "app"],
        "evidence": ["build log", "py_compile", "npm build", "platform compile output"],
    },
    {
        "id": "quality_gate",
        "title": "Relevant Cevita or Chairman quality gate passed",
        "required_for": ["document", "ppt", "pdf", "website", "visual", "package", "installer"],
        "evidence": ["quality_gate_latest.json", "chairman_web_quality_gate result", "layout checker result", "Chairman file style gate result"],
    },
    {
        "id": "visual_or_browser_verification",
        "title": "UI, website, image or visual deliverable was verified with screenshot or measurable browser evidence",
        "required_for": ["website", "visual", "frontend", "mobile", "desktop-ui"],
        "evidence": ["screenshot path", "browser screenshot metrics", "rendered preview PNG/PDF"],
    },
    {
        "id": "package_content_check",
        "title": "Package or source zip contents were inspected",
        "required_for": ["package", "installer", "source-zip"],
        "evidence": ["zip file count", "required entries", "forbidden private/cache entry scan"],
    },
    {
        "id": "install_or_runtime_check",
        "title": "Installer, local runtime or launched app was checked when the task changes an installable program",
        "required_for": ["installer", "desktop-app", "mobile-app", "daemon"],
        "evidence": ["local install directory check", "process/watchdog restart", "runtime smoke test"],
    },
    {
        "id": "d_drive_delivery",
        "title": "Final user-facing files are on D drive with clear clickable roles",
        "required_for": ["deliverable", "package", "source-zip", "preview"],
        "evidence": ["D-drive final path", "role label such as installer/source/preview", "history_repository separation"],
    },
    {
        "id": "cleanup_audit",
        "title": "C drive and generated-cache cleanup audit was run after substantial local work",
        "required_for": ["build", "browser-test", "package", "long-task", "installer"],
        "evidence": ["cleanup-audit JSON", "candidate count", "safe cleanup path"],
    },
]


def delivery_protocol(task: str = "", project_root: str | None = None) -> dict[str, Any]:
    return {
        "ok": True,
        "protocol": "Cevita Delivery Evidence Protocol",
        "version": DELIVERY_EVIDENCE_PROTOCOL_VERSION,
        "task": task,
        "project_root": project_root,
        "hard_rule": (
            "Do not claim a deliverable is finished until the applicable evidence "
            "items are produced by scripts, rendered previews, package inspection, "
            "runtime checks or cleanup audit."
        ),
        "required_evidence": REQUIRED_DELIVERY_EVIDENCE,
    }


def render_delivery_protocol_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# Cevita Delivery Evidence Protocol",
        "",
        f"- version: {payload['version']}",
        f"- task: {payload.get('task') or ''}",
        f"- project_root: {payload.get('project_root') or ''}",
        "",
        payload["hard_rule"],
        "",
        "## Required Evidence",
    ]
    for item in payload["required_evidence"]:
        lines.append("")
        lines.append(f"### {item['id']}")
        lines.append(f"- title: {item['title']}")
        lines.append(f"- required_for: {', '.join(item['required_for'])}")
        lines.append(f"- evidence: {', '.join(item['evidence'])}")
    return "\n".join(lines) + "\n"


def _contains_all_required_ids(payload: dict[str, Any]) -> bool:
    ids = {str(item.get("id", "")) for item in payload.get("required_evidence", [])}
    required = {
        "startup_context",
        "permission_preflight",
        "build_or_syntax_check",
        "quality_gate",
        "visual_or_browser_verification",
        "package_content_check",
        "install_or_runtime_check",
        "d_drive_delivery",
        "cleanup_audit",
    }
    return required <= ids


def _current_runtime_rule_present(paths: CevitaPaths) -> bool:
    candidates = [
        paths.operating_rules,
        paths.global_kernel,
        Path(r"D:\Cevita\runtime\core\chairman_operating_habits.md"),
    ]
    for candidate in candidates:
        if not candidate.exists():
            continue
        text = candidate.read_text(encoding="utf-8-sig", errors="replace")
        if "Cevita Delivery Evidence Protocol" in text and "cleanup_audit" in text:
            return True
    return False


def audit_delivery_protocol(
    paths: CevitaPaths,
    *,
    task: str = "",
    project_root: str | None = None,
    write_report: bool = True,
) -> dict[str, Any]:
    payload = delivery_protocol(task=task, project_root=project_root)
    checks = [
        {
            "name": "protocol_has_required_ids",
            "ok": _contains_all_required_ids(payload),
            "detail": "Protocol includes startup, permission, build, quality, visual, package, install, D-drive and cleanup evidence.",
        },
        {
            "name": "protocol_version_current",
            "ok": payload["version"] == DELIVERY_EVIDENCE_PROTOCOL_VERSION,
            "detail": DELIVERY_EVIDENCE_PROTOCOL_VERSION,
        },
        {
            "name": "runtime_rule_present",
            "ok": _current_runtime_rule_present(paths),
            "detail": "Runtime operating rules or hard memory contains the delivery evidence protocol.",
        },
    ]
    result = {
        **payload,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "checks": checks,
        "ok": all(item["ok"] for item in checks),
    }

    report_paths: list[str] = []
    if write_report:
        report_dir = paths.reports / "delivery_protocol"
        report_dir.mkdir(parents=True, exist_ok=True)
        latest_json = report_dir / "delivery_protocol_latest.json"
        latest_md = report_dir / "delivery_protocol_latest.md"
        latest_json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8-sig")
        latest_md.write_text(render_delivery_protocol_markdown(payload), encoding="utf-8-sig", newline="\n")
        result["report_path"] = str(latest_md)
        result["json_path"] = str(latest_json)
        report_paths.extend([str(latest_md), str(latest_json)])

    store = CevitaStore(paths)
    store.init()
    result["audit_id"] = store.write_audit(
        event="delivery_protocol.audit",
        action="quality.audit",
        target=project_root or str(paths.home),
        risk_level="L0",
        result="ok" if result["ok"] else "failed",
        reason="Cevita delivery evidence protocol audited",
        evidence=report_paths + [item["name"] for item in checks if not item["ok"]],
    )
    return result

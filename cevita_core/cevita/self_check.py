from __future__ import annotations

import json
import os
import re
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .asset_registry import audit_asset_registry
from .cleanup import audit_cleanup
from .config import CevitaPaths
from .delivery_protocol import audit_delivery_protocol
from .learning_vault import audit_learning_vault, init_learning_vault
from .life_kernel import audit_life_kernel
from .licensing import license_status
from .memory_tree import build_memory_tree
from .permission_requests import approve_permission_request, create_permission_request, permission_request_status
from .permissions import preflight
from .privacy import privacy_status
from .problem_loop import problem_loop_status
from .quality_gate import audit_deliverables
from .resident import resident_status, resident_tick
from .self_evolution import audit_self_evolution
from .store import CevitaStore
from .system_diagnostics import audit_system_noise
from .text_normalizer import normalize_chairman_text


CHAIRMAN = "\u4e3b\u5e2d"
CEVITA_CN = "\u80fd\u529b\u8fdb\u5316\u4f53"


def _now_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def _check(name: str, ok: bool, detail: str, evidence: Any = None) -> dict[str, Any]:
    return {"name": name, "ok": bool(ok), "detail": detail, "evidence": evidence}


def _memory_counts(store: CevitaStore) -> dict[str, int]:
    with store.connect() as conn:
        rows = conn.execute("select type, count(*) as count from memory group by type").fetchall()
        edges = conn.execute("select count(*) as count from edges").fetchone()["count"]
        audits = conn.execute("select count(*) as count from audit").fetchone()["count"]
    counts = {row["type"]: int(row["count"]) for row in rows}
    counts["edges"] = int(edges)
    counts["audit"] = int(audits)
    return counts


def _has_mojibake(text: str) -> bool:
    markers = [chr(code) for code in (0x6D93, 0x9473, 0x7039, 0x93C2, 0x951B, 0x7EC1, 0x7F01)]
    return any(marker in text for marker in markers)


def _scan_powershell_safety(root: Path) -> list[str]:
    findings: list[str] = []
    scripts_root = root / "plugins" / "cevita" / "scripts"
    if not scripts_root.exists():
        return findings
    assignment = re.compile(r"(?im)^\s*\$home\s*=")
    dangerous_command = re.compile(r"(?i)\b(Remove-Item|Move-Item)\b.*\$home\b")
    for script_path in scripts_root.rglob("*.ps1"):
        text = script_path.read_text(encoding="utf-8-sig", errors="replace")
        if assignment.search(text):
            findings.append(f"{script_path}: custom $home assignment is forbidden")
        for line_number, line in enumerate(text.splitlines(), start=1):
            if dangerous_command.search(line):
                findings.append(f"{script_path}:{line_number}: command must not target $HOME/$home")
    return findings


def _personal_plugin_status(root: Path) -> dict[str, Any]:
    codex_config = Path.home() / ".codex" / "config.toml"
    codex = tomllib.loads(codex_config.read_text(encoding="utf-8-sig"))
    personal_source = codex.get("marketplaces", {}).get("personal", {}).get("source", "")
    marketplace_root_text = str(personal_source)
    if marketplace_root_text.startswith("\\\\?\\"):
        marketplace_root_text = marketplace_root_text[4:]
    marketplace_root = Path(marketplace_root_text).expanduser().resolve()
    marketplace_candidates = [
        marketplace_root / "plugins" / "marketplace.json",
        marketplace_root / ".agents" / "plugins" / "marketplace.json",
        Path.home() / ".agents" / "plugins" / "marketplace.json",
    ]
    personal_marketplace = next((candidate for candidate in marketplace_candidates if candidate.exists()), marketplace_candidates[0])
    personal_plugin = marketplace_root / "plugins" / "cevita"
    if not personal_plugin.exists():
        personal_plugin = Path.home() / "plugins" / "cevita"
    if not personal_plugin.exists():
        personal_plugin = marketplace_root / "plugins" / "cevita"
    if not personal_plugin.exists():
        personal_plugin = Path.home() / "plugins" / "cevita"
    marketplace_payload = json.loads(personal_marketplace.read_text(encoding="utf-8-sig"))
    plugin_payload = json.loads((personal_plugin / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8-sig"))
    plugin_entries = {entry.get("name"): entry for entry in marketplace_payload.get("plugins", [])}
    installed = (
        (
            codex.get("plugins", {}).get("cevita@personal", {}).get("enabled") is True
            or codex.get("plugins", {}).get("cevita@personal", {}).get("enabled") is True
        )
        and marketplace_root.exists()
        and ("cevita" in plugin_entries or "cevita" in plugin_entries)
        and plugin_payload.get("name") in {"cevita", "cevita"}
        and (personal_plugin / ".mcp.json").exists()
    )
    return {
        "installed": installed,
        "codex_config": str(codex_config),
        "personal_marketplace": str(personal_marketplace),
        "personal_plugin": str(personal_plugin),
        "personal_source": personal_source,
        "workspace_root": str(root),
    }


def run_self_check(
    paths: CevitaPaths,
    project_root: str | None = None,
    write_report: bool = True,
) -> dict[str, Any]:
    store = CevitaStore(paths)
    store.init()
    root = Path(project_root).expanduser().resolve() if project_root else None
    checks: list[dict[str, Any]] = []

    kernel_text = paths.global_kernel.read_text(encoding="utf-8-sig") if paths.global_kernel.exists() else ""
    rules_text = paths.operating_rules.read_text(encoding="utf-8-sig") if paths.operating_rules.exists() else ""
    checks.append(_check("global_kernel_exists", paths.global_kernel.exists(), str(paths.global_kernel)))
    checks.append(_check("chairman_rule_present", CHAIRMAN in kernel_text, "Global kernel contains Chairman title."))
    checks.append(_check("cevita_public_name_present", "Cevita" in kernel_text and CEVITA_CN in kernel_text, "Global kernel contains Cevita public naming."))
    old_name = ("smart" + "brain").lower()
    checks.append(_check("cevita_identity_only_present", "Cevita" in kernel_text and old_name not in kernel_text.lower(), "Global kernel uses only Cevita / 能力进化体 as product identity."))
    checks.append(_check("owner_unlock_rule_present", "Windows boot password/PIN" in kernel_text, "Owner confirmation rule is present."))
    checks.append(_check("self_evolution_rule_present", "Self-evolution/self-purification" in kernel_text, "Self-evolution/self-purification is a hard product dimension."))
    checks.append(_check("life_kernel_rule_present", "Cevita Life Kernel" in kernel_text, "Life Kernel is a hard functional life-like operating layer."))
    checks.append(_check("all_file_layout_rule_present", "all-file layout rules" in rules_text or "Word, Excel, PPT, PDF" in rules_text, "Chairman all-file layout/table rule is present."))
    checks.append(_check("global_kernel_no_mojibake", not _has_mojibake(kernel_text), "Global kernel should not contain Chinese mojibake markers."))

    counts = _memory_counts(store)
    checks.append(_check("sqlite_memory_ready", paths.sqlite_path.exists(), str(paths.sqlite_path), counts))

    license_payload = license_status(paths)
    checks.append(
        _check(
            "license_system_runs",
            license_payload.get("ok") in {True, False} and "machine_fingerprint" in license_payload,
            "Cevita licensing layer can compute a machine fingerprint and validate a local license file.",
            license_payload,
        )
    )

    vault_status = init_learning_vault(paths)
    checks.append(
        _check(
            "learning_vault_ready",
            vault_status.get("ok") is True and paths.vault_queue.exists() and paths.vault_source_registry.exists(),
            "Cevita learning vault exists with manifest, queue and source registry.",
            vault_status,
        )
    )

    asset_status = audit_asset_registry(paths)
    checks.append(
        _check(
            "software_asset_registry_ready",
            asset_status.get("ok") is True,
            "Cevita local software asset memory is available.",
            asset_status,
        )
    )

    normalization = normalize_chairman_text("在 Cevita / 能力进化体 语境里，能力净化器应该按语音错误理解。")
    checks.append(
        _check(
            "contextual_voice_normalizer_ready",
            normalization.changed and normalization.normalized.count("能力进化体") >= 2,
            "Speech-to-text aliases are only normalized in Cevita context.",
            normalization.to_dict(),
        )
    )

    quality_probe = paths.reports / "self_check_quality_probe.txt"
    quality_probe.write_text("Cevita / 能力进化体 quality gate probe.\n", encoding="utf-8-sig", newline="\n")
    quality_status = audit_deliverables(
        paths,
        [str(quality_probe)],
        project="self-check",
        required_terms=["Cevita", "能力进化体"],
        write_report=True,
    )
    checks.append(
        _check(
            "quality_gate_runs",
            quality_status.get("ok") is True,
            "Cevita quality gate can audit a deliverable and write evidence.",
            {
                "report_path": quality_status.get("report_path"),
                "audit_id": quality_status.get("audit_id"),
            },
        )
    )

    delivery_protocol_status = audit_delivery_protocol(
        paths,
        task="Cevita self-check",
        project_root=str(root) if root else None,
        write_report=True,
    )
    checks.append(
        _check(
            "delivery_evidence_protocol_ready",
            delivery_protocol_status.get("ok") is True,
            "Cevita core includes the delivery evidence protocol and can write audit evidence for it.",
            {
                "version": delivery_protocol_status.get("version"),
                "report_path": delivery_protocol_status.get("report_path"),
                "audit_id": delivery_protocol_status.get("audit_id"),
                "failed_checks": [
                    item.get("name")
                    for item in delivery_protocol_status.get("checks", [])
                    if not item.get("ok")
                ],
            },
        )
    )

    system_status = audit_system_noise(paths, write_report=True)
    checks.append(
        _check(
            "system_diagnostics_runs",
            system_status.get("ok") is True,
            "Cevita can audit scheduled tasks/startup entries for command-window popups without changing settings.",
            {
                "report_path": system_status.get("report_path"),
                "suspicious_task_count": system_status.get("suspicious_task_count"),
                "frequent_task_count": system_status.get("frequent_task_count"),
            },
        )
    )

    resident_privacy = privacy_status(paths)
    checks.append(
        _check(
            "resident_privacy_policy_ready",
            resident_privacy.get("local_only") is True
            and resident_privacy.get("default_capture", {}).get("file_content") is False
            and resident_privacy.get("default_capture", {}).get("network_upload") is False,
            "Cevita Resident defaults to local-only metadata and blocks sensitive content capture.",
            resident_privacy,
        )
    )
    resident_probe = resident_tick(paths, roots=[str(root or paths.home)], write_memory=True, export_tree=True)
    checks.append(
        _check(
            "resident_memory_tree_runs",
            resident_probe.get("ok") is True
            and resident_probe.get("metadata", {}).get("content_read") is False
            and bool(resident_probe.get("tree_path")),
            "Cevita Resident can tick without reading file content and can update the memory tree.",
            {
                "state_file": resident_probe.get("state_file"),
                "tree_path": resident_probe.get("tree_path"),
                "content_read": resident_probe.get("metadata", {}).get("content_read"),
            },
        )
    )
    resident_state = resident_status(paths)
    checks.append(
        _check(
            "resident_status_ready",
            resident_state.get("ok") is True and Path(str(resident_state.get("memory_tree", ""))).exists(),
            "Cevita Resident status reports the local memory tree location.",
            resident_state,
        )
    )
    memory_tree = build_memory_tree(paths, limit=120)
    growth = memory_tree.get("growth", {})
    level_labels = {str(level.get("label", "")) for level in growth.get("levels", [])}
    checks.append(
        _check(
            "growth_trunk_self_learning_ready",
            growth.get("center") is True
            and "Doctor-level / 博士级" in level_labels
            and "Industry Leader / 行业领先者" in level_labels
            and growth.get("metrics", {}).get("growth_score", -1) >= 0
            and len(growth.get("growth_loops", [])) >= 5,
            "Cevita memory tree must include a central self-learning growth trunk from beginner to industry leader.",
            {
                "current_level": growth.get("current_level"),
                "target_level": growth.get("target_level"),
                "metrics": growth.get("metrics"),
                "growth_loop_count": len(growth.get("growth_loops", [])),
            },
        )
    )

    permission_result = preflight(["file.write"], paths=[str(paths.reports / "self_check_probe.txt")], cevita_paths=paths)
    checks.append(_check("permission_preflight_runs", permission_result.blocking_type in {"NONE", "PERMISSION_BLOCKED"}, permission_result.reason, permission_result.__dict__))

    permission_request = create_permission_request(
        paths,
        actions=["file.write"],
        target_paths=[str(paths.reports / "self_check_permission_probe.txt")],
        purpose="Cevita self-check permission request loop probe",
        requester="self-check",
        minutes=5,
    )
    permission_approval = approve_permission_request(
        paths,
        request_id=permission_request["request"]["request_id"],
        minutes=5,
        note="self-check approval",
    )
    permission_status = permission_request_status(paths, request_id=permission_request["request"]["request_id"])
    permission_status_request = permission_status.get("request") or {}
    checks.append(
        _check(
            "permission_request_loop_runs",
            permission_request.get("ok") is True
            and permission_approval.get("ok") is True
            and permission_status_request.get("status") == "approved",
            "Cevita can create an auditable permission request and turn approval into capability grants.",
            {
                "request_id": permission_request.get("request", {}).get("request_id"),
                "status": permission_status_request.get("status"),
                "grant_count": len(permission_approval.get("grants", [])),
            },
        )
    )

    self_evolution_status = audit_self_evolution(paths, write_report=True)
    checks.append(
        _check(
            "self_evolution_loop_audited",
            self_evolution_status.get("ok") is True,
            "Cevita can report its assisted self-evolution/self-purification loop with local evidence.",
            {
                "mode": self_evolution_status.get("mode"),
                "score": self_evolution_status.get("score"),
                "report_path": self_evolution_status.get("latest_report_path"),
            },
        )
    )

    problem_loop = problem_loop_status(paths, project="cevita", write_report=True)
    checks.append(
        _check(
            "problem_loop_audited",
            bool(problem_loop.get("latest_report_path")),
            "Cevita can audit the discover-remember-correct problem loop with local evidence.",
            {
                "ok": problem_loop.get("ok"),
                "overall_percent": problem_loop.get("overall_percent"),
                "scores": problem_loop.get("scores"),
                "problem_counts": problem_loop.get("problem_counts"),
                "report_path": problem_loop.get("latest_report_path"),
            },
        )
    )

    life_status = audit_life_kernel(
        paths,
        event="self-check",
        outcome="ok",
        task="Cevita self-check",
        write_report=True,
    )
    checks.append(
        _check(
            "life_kernel_audited",
            life_status.get("ok") is True and life_status.get("health", {}).get("score", 0) >= 50,
            "Cevita Life Kernel can audit identity, health, emotion-like state, survival pressure and safety boundary.",
            {
                "health": life_status.get("health"),
                "dominant_emotion": life_status.get("emotion_state", {}).get("dominant"),
                "life_state_path": life_status.get("life_state_path"),
                "report_path": life_status.get("latest_report_path"),
            },
        )
    )

    try:
        from .mcp_server import PROMPTS, TOOLS

        tool_names = sorted(TOOLS)
        checks.append(_check("mcp_tools_registered", len(tool_names) >= 8, "MCP tool registry loaded.", tool_names))
        prompt_names = sorted(PROMPTS)
        checks.append(_check("mcp_prompts_registered", "cevita_startup" in prompt_names, "MCP startup prompt registered.", prompt_names))
    except Exception as exc:
        checks.append(_check("mcp_tools_registered", False, str(exc)))

    if root:
        plugin_json = root / "plugins" / "cevita" / ".codex-plugin" / "plugin.json"
        mcp_json = root / "plugins" / "cevita" / ".mcp.json"
        marketplace = root / ".agents" / "plugins" / "marketplace.json"
        visualizer = root / "cevita_visualizer" / "src" / "main.js"
        graph = root / "cevita_visualizer" / "data" / "neuron_graph.json"
        powershell_findings = _scan_powershell_safety(root)
        checks.append(
            _check(
                "powershell_home_variable_guard",
                not powershell_findings,
                "PowerShell scripts must not use $home/$HOME as custom variables or cleanup targets.",
                powershell_findings,
            )
        )

        personal_status: dict[str, Any] | None = None
        personal_plugin_path: Path | None = None
        personal_marketplace_path: Path | None = None
        try:
            personal_status = _personal_plugin_status(root)
            personal_plugin_path = Path(str(personal_status.get("personal_plugin", "")))
            personal_marketplace_path = Path(str(personal_status.get("personal_marketplace", "")))
        except Exception:
            personal_status = None

        personal_plugin_json = personal_plugin_path / ".codex-plugin" / "plugin.json" if personal_plugin_path else None
        personal_mcp_json = personal_plugin_path / ".mcp.json" if personal_plugin_path else None
        plugin_manifest_ok = plugin_json.exists() or bool(personal_plugin_json and personal_plugin_json.exists())
        plugin_mcp_ok = mcp_json.exists() or bool(personal_mcp_json and personal_mcp_json.exists())
        marketplace_ok = marketplace.exists() or bool(personal_marketplace_path and personal_marketplace_path.exists())
        checks.append(
            _check(
                "plugin_manifest_exists",
                plugin_manifest_ok,
                "Cevita plugin manifest exists in project plugin path or Codex personal marketplace.",
                {
                    "project": str(plugin_json),
                    "personal": str(personal_plugin_json) if personal_plugin_json else None,
                },
            )
        )
        checks.append(
            _check(
                "plugin_mcp_config_exists",
                plugin_mcp_ok,
                "Cevita MCP config exists in project plugin path or Codex personal marketplace.",
                {
                    "project": str(mcp_json),
                    "personal": str(personal_mcp_json) if personal_mcp_json else None,
                },
            )
        )
        checks.append(
            _check(
                "repo_marketplace_exists",
                marketplace_ok,
                "Cevita marketplace exists in project repo or Codex personal marketplace.",
                {
                    "project": str(marketplace),
                    "personal": str(personal_marketplace_path) if personal_marketplace_path else None,
                },
            )
        )
        visualizer_dir = root / "cevita_visualizer"
        visualizer_ok = (visualizer.exists() and graph.exists()) or not visualizer_dir.exists()
        checks.append(
            _check(
                "visualizer_exists",
                visualizer_ok,
                "Three.js visualizer is complete when installed; core-only installs may omit it.",
                {
                    "app": str(visualizer),
                    "graph": str(graph),
                    "installed": visualizer_dir.exists(),
                },
            )
        )

        try:
            status = personal_status or _personal_plugin_status(root)
            require_codex_plugin = os.environ.get("CEVITA_REQUIRE_CODEX_PLUGIN") == "1"
            ok = status["installed"] or not require_codex_plugin
            detail = (
                "Codex personal marketplace and Cevita plugin are configured."
                if status["installed"]
                else "Codex personal plugin is not installed; this is optional for core tester installs."
            )
            checks.append(_check("codex_personal_plugin_enabled", ok, detail, status))
        except Exception as exc:
            require_codex_plugin = os.environ.get("CEVITA_REQUIRE_CODEX_PLUGIN") == "1"
            detail = (
                str(exc)
                if require_codex_plugin
                else f"Codex personal plugin check skipped for core tester install: {exc}"
            )
            checks.append(_check("codex_personal_plugin_enabled", not require_codex_plugin, detail))

        try:
            cleanup_report = audit_cleanup(paths, project_root=str(root), write_report=False)
            checks.append(
                _check(
                    "cleanup_audit_runs",
                    cleanup_report.get("ok") is True,
                    f"{cleanup_report.get('candidate_count', 0)} cleanup candidates detected.",
                    {
                        "candidate_count": cleanup_report.get("candidate_count", 0),
                        "reclaimable_bytes": cleanup_report.get("reclaimable_bytes", 0),
                        "archive_root": cleanup_report.get("archive_root"),
                    },
                )
            )
        except Exception as exc:
            checks.append(_check("cleanup_audit_runs", False, str(exc)))

    ok = all(item["ok"] for item in checks)
    report = {
        "ok": ok,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "cevita_home": str(paths.home),
        "project_root": str(root) if root else None,
        "checks": checks,
    }

    if write_report:
        paths.reports.mkdir(parents=True, exist_ok=True)
        json_path = paths.reports / f"self_check_{_now_stamp()}.json"
        latest_json = paths.reports / "self_check_latest.json"
        latest_md = paths.reports / "self_check_latest.md"
        text = json.dumps(report, ensure_ascii=False, indent=2)
        json_path.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        latest_json.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        lines = ["# Cevita Self Check", "", f"- ok: {ok}", f"- checked_at: {report['checked_at']}", ""]
        for item in checks:
            mark = "PASS" if item["ok"] else "FAIL"
            lines.append(f"- {mark}: {item['name']} - {item['detail']}")
        latest_md.write_text("\n".join(lines) + "\n", encoding="utf-8-sig", newline="\n")
        report["report_path"] = str(latest_md)
        report["json_path"] = str(latest_json)

    store.write_audit(
        event="self_check",
        action="system.self_check",
        target=str(paths.home),
        risk_level="L0",
        result="ok" if ok else "failed",
        reason="Cevita self-check completed",
        evidence=[item["name"] for item in checks if not item["ok"]],
    )
    return report


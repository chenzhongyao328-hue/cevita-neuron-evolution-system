from __future__ import annotations

"""Local Cevita mini model.

This is not a base LLM trainer. It is a small local capability model that
compresses Cevita memory, corrections, quality gates, permissions, cleanup
signals and agent compatibility evidence into reusable rules and task checks.
It is intentionally dependency-free so it can run on a tester's own computer.
"""

import json
import os
import platform
import re
import subprocess
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from .cleanup import audit_cleanup
from .config import CevitaPaths
from .evolution_cycle import run_evolution_cycle
from .learning_vault import audit_learning_vault
from .local_compute import local_compute_status, write_local_compute_report
from .memory_tree import export_memory_tree
from .permissions import preflight as permission_preflight
from .privacy import privacy_status
from .problem_loop import problem_loop_status
from .self_evolution import audit_self_evolution
from .store import CevitaStore, MemoryRecord, utc_now


MODEL_VERSION = "0.3.25-cross-platform-release"

CAPABILITY_PATTERNS: dict[str, list[str]] = {
    "memory": ["memory", "记忆", "记住", "历史", "上下文", "习惯"],
    "correction_loop": ["correction", "纠错", "错误", "问题", "不犯", "闭环", "复发"],
    "quality_gate": ["quality", "质量", "自检", "检查", "预览", "截图", "渲染", "交付"],
    "layout_aesthetic": ["layout", "排版", "空白", "压住", "咬住", "字体", "视觉", "审美"],
    "file_style": ["file style", "company file", "document style", "italic", "line spacing", "行距", "斜体", "字体", "文件规则"],
    "brand_vi": ["vi", "brand", "brand identity", "logo", "palette", "template", "公司vi", "公司VI", "品牌", "模板"],
    "table_layout": ["table width", "column width", "equal width", "wrap balance", "表格", "列宽", "平均宽度", "平均分配", "换行"],
    "permission": ["permission", "权限", "授权", "密码", "银行", "隐私", "上传", "导出"],
    "cleanup": ["cleanup", "清理", "磁盘", "C盘", "缓存", "临时"],
    "installer": ["install", "安装", "启动", "开机", "黑框", "压缩包", "版本"],
    "agent_compat": ["mcp", "agent", "codex", "claude", "antigravity", "cloud code"],
    "commercial_activation": ["activation key", "online activation", "seat limit", "license server", "one machine", "commercial order"],
    "auto_update": ["update manifest", "sha256", "download update", "latest version", "package download"],
    "local_compute": ["gpu", "cpu", "闲置", "token", "本地算力", "深度学习", "进化"],
}

DEFAULT_RULES: dict[str, str] = {
    "memory": "Load local memory and project lessons before acting; do not rely on temporary conversation memory alone.",
    "correction_loop": "When a mistake is corrected, record it, promote repeated mistakes into a hard rule, and verify that the mistake does not recur.",
    "quality_gate": "Before delivering files, websites, images, PPT, PDF or packages, run a concrete quality gate or rendered preview.",
    "layout_aesthetic": "Allocate space by content density; if upper content is crowded and lower space is empty, re-layout before delivery.",
    "file_style": "Chairman-facing files must apply font, no-italic, compact spacing and table-width rules through scripts and gates, not memory alone.",
    "brand_vi": "Company/customer/association/investor materials must load the relevant VI, logo/template and brand palette before generation.",
    "table_layout": "Tables must size short structural columns narrowly and allocate remaining width to dense narrative columns by wrapped-line balance.",
    "permission": "Default to local-only metadata; private content and external export require explicit scoped authorization.",
    "cleanup": "Run dry-run cleanup audits after substantial work and never delete user files or final deliverables.",
    "installer": "Installer claims must match tested behavior, version numbers and startup entries.",
    "agent_compat": "Expose Cevita through standard CLI and MCP so Codex, Claude Code, Antigravity and generic MCP clients can use it.",
    "commercial_activation": "Commercial installs should activate online with an order id and activation key, then enforce the signed machine-bound license locally.",
    "auto_update": "Update checks must read a manifest, compare versions, download to D-drive temp when possible, and verify size plus SHA256 before install prompts.",
    "local_compute": "Use local CPU for always-on metadata/model updates; use GPU only during idle windows when owner consent and a real local backend are both present.",
}


def _json_read(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default


def _json_write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def _model_dir(paths: CevitaPaths) -> Path:
    return paths.index / "mini_model"


def _model_path(paths: CevitaPaths) -> Path:
    return paths.index / "mini_model.json"


def _rules_path(paths: CevitaPaths) -> Path:
    return paths.index / "mini_model_rules.json"


def _latest_report_path(paths: CevitaPaths) -> Path:
    return paths.reports / "mini_model" / "mini_model_latest.json"


def _iter_recent_memory(store: CevitaStore, *, limit: int = 900) -> list[dict[str, Any]]:
    with store.connect() as conn:
        rows = conn.execute(
            """
            select id, type, project, text, source, confidence, created_at, updated_at, metadata_json
            from memory
            where status = 'active'
            order by updated_at desc
            limit ?
            """,
            (limit,),
        ).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        try:
            item["metadata"] = json.loads(item.pop("metadata_json") or "{}")
        except json.JSONDecodeError:
            item["metadata"] = {}
        out.append(item)
    return out


def _memory_counts(store: CevitaStore) -> dict[str, int]:
    with store.connect() as conn:
        rows = conn.execute("select type, count(*) as count from memory group by type").fetchall()
        edge_count = conn.execute("select count(*) as count from edges").fetchone()["count"]
        audit_count = conn.execute("select count(*) as count from audit").fetchone()["count"]
    counts = {str(row["type"]): int(row["count"]) for row in rows}
    counts["edges"] = int(edge_count)
    counts["audit"] = int(audit_count)
    return counts


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[A-Za-z0-9_+\-.]{2,}|[\u4e00-\u9fff]{1,4}", text.lower())
    stop = {"the", "and", "for", "with", "this", "that", "from", "into", "true", "false"}
    return [token for token in tokens if token not in stop]


def _score_capabilities(text: str) -> Counter[str]:
    lowered = text.lower()
    scores: Counter[str] = Counter()
    for capability, patterns in CAPABILITY_PATTERNS.items():
        for pattern in patterns:
            if pattern.lower() in lowered:
                scores[capability] += 2
        if capability in lowered:
            scores[capability] += 1
    return scores


def _rule_candidates(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    token_counts: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        text = str(row.get("text", ""))
        scores = _score_capabilities(text)
        if not scores:
            continue
        for capability, score in scores.items():
            if score <= 0:
                continue
            grouped[capability].append(row)
            token_counts[capability].update(_tokenize(text))

    rules: list[dict[str, Any]] = []
    for capability, evidence in sorted(grouped.items(), key=lambda pair: len(pair[1]), reverse=True):
        recent = evidence[:5]
        confidence = min(0.98, 0.55 + len(evidence) / 30)
        rules.append(
            {
                "capability": capability,
                "rule": DEFAULT_RULES.get(capability, f"Apply learned local Cevita rule for {capability}."),
                "evidence_count": len(evidence),
                "confidence": round(confidence, 3),
                "keywords": [term for term, _ in token_counts[capability].most_common(12)],
                "evidence_ids": [str(item.get("id", "")) for item in recent if item.get("id")],
            }
        )
    for capability, rule in DEFAULT_RULES.items():
        if not any(item["capability"] == capability for item in rules):
            rules.append(
                {
                    "capability": capability,
                    "rule": rule,
                    "evidence_count": 0,
                    "confidence": 0.45,
                    "keywords": [],
                    "evidence_ids": [],
                }
            )
    return rules


def _detect_agents(project_root: str | None = None) -> dict[str, Any]:
    found: dict[str, Any] = {
        "codex": {"configured": False, "evidence": []},
        "claude_code": {"configured": False, "evidence": []},
        "antigravity": {"configured": False, "evidence": []},
        "generic_mcp": {"configured": False, "evidence": []},
    }
    root = Path(project_root).expanduser().resolve() if project_root else None
    candidates = []
    if root:
        candidates.extend([root / "plugins" / "cevita" / ".mcp.json", root / ".mcp.json"])
    candidates.extend(
        [
            Path.home() / ".codex" / "config.toml",
            Path.home() / "cevita_marketplace" / "plugins" / "cevita" / ".mcp.json",
            Path.home() / ".claude.json",
            Path.home() / ".config" / "claude" / "claude_desktop_config.json",
        ]
    )
    for path in candidates:
        if path.exists():
            text = path.read_text(encoding="utf-8-sig", errors="replace")[:20000]
            lower = text.lower()
            if "cevita" in lower and "codex" in str(path).lower():
                found["codex"]["configured"] = True
                found["codex"]["evidence"].append(str(path))
            if "cevita" in lower and ("claude" in str(path).lower() or "mcpservers" in lower or "mcp_servers" in lower):
                found["claude_code"]["configured"] = True
                found["claude_code"]["evidence"].append(str(path))
            if "cevita" in lower and "mcp" in lower:
                found["generic_mcp"]["configured"] = True
                found["generic_mcp"]["evidence"].append(str(path))
    for cmd in ["claude", "antigravity", "codex"]:
        exe = None
        try:
            exe = subprocess.run(
                ["where" if platform.system().lower() == "windows" else "which", cmd],
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                check=False,
            ).stdout.strip().splitlines()
        except Exception:
            exe = []
        if exe:
            key = "claude_code" if cmd == "claude" else cmd
            if key in found:
                found[key]["command"] = exe[0]
    if found["generic_mcp"]["configured"]:
        found["antigravity"]["configured"] = found["antigravity"]["configured"] or False
    return found


def _compute_profile(paths: CevitaPaths, policy: dict[str, Any] | None = None) -> dict[str, Any]:
    return local_compute_status(paths, policy=policy)


def update_mini_model(
    paths: CevitaPaths,
    *,
    project: str = "cevita",
    project_root: str | None = None,
    reason: str = "manual",
    write_report: bool = True,
    write_memory: bool = True,
    local_compute_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    store = CevitaStore(paths)
    store.init()
    rows = _iter_recent_memory(store)
    counts = _memory_counts(store)
    rules = _rule_candidates(rows)
    vault = audit_learning_vault(paths)
    self_evolution = audit_self_evolution(paths, write_report=False)
    problems = problem_loop_status(paths, project=project, write_report=False)
    privacy = privacy_status(paths)
    compute = local_compute_override or _compute_profile(paths, policy={"local_compute": privacy.get("local_compute", {})})
    agents = _detect_agents(project_root)

    skill_scores = {}
    for rule in rules:
        evidence_score = min(40, int(rule["evidence_count"]) * 3)
        confidence_score = int(float(rule["confidence"]) * 40)
        gate_bonus = 10 if rule["capability"] in {"quality_gate", "correction_loop", "permission"} else 5
        skill_scores[rule["capability"]] = min(100, evidence_score + confidence_score + gate_bonus)

    quality_contract = {
        "before_task": [
            "load_startup_context",
            "query_mini_model",
            "permission_preflight_for_sensitive_actions",
        ],
        "before_delivery": [
            "run_quality_gate_or_render_preview",
            "run_chairman_file_style_gate",
            "block_italic_spacing_and_lazy_equal_width_table_failures",
            "run_problem_loop_check_for_repeated_failures",
            "record_new_corrections",
        ],
        "privacy_default": "metadata_only_local_first",
    }

    model = {
        "ok": True,
        "model": "Cevita Mini Model",
        "public_name": "Cevita / 能力进化体",
        "version": MODEL_VERSION,
        "updated_at": utc_now(),
        "project": project,
        "reason": reason,
        "engine": compute.get("mode", compute.get("default_engine", "local-symbolic-memory-model")),
        "token_free": True,
        "local_compute": compute,
        "truth_boundary": compute["truth_boundary"],
        "memory_counts": counts,
        "skill_scores": skill_scores,
        "rules": rules,
        "quality_contract": quality_contract,
        "agent_interfaces": agents,
        "learning_vault": {
            "queue_total": vault.get("queue_count", 0),
            "queue_pending": vault.get("queue_pending_count", 0),
            "queue_processed": vault.get("queue_processed_count", 0),
            "knowledge_index_count": vault.get("knowledge_index_count", 0),
        },
        "self_evolution": {
            "mode": self_evolution.get("mode"),
            "score": self_evolution.get("score"),
            "ok": self_evolution.get("ok"),
        },
        "problem_loop": {
            "overall_percent": problems.get("overall_percent"),
            "scores": problems.get("scores"),
            "counts": problems.get("problem_counts"),
        },
        "privacy": {
            "local_only": privacy.get("local_only"),
            "default_capture": privacy.get("default_capture", {}),
            "blocked_categories": privacy.get("blocked_categories", []),
        },
        "outputs": {
            "model": str(_model_path(paths)),
            "rules": str(_rules_path(paths)),
            "latest_report": str(_latest_report_path(paths)),
        },
    }
    rules_payload = {
        "version": MODEL_VERSION,
        "updated_at": model["updated_at"],
        "rules": rules,
        "quality_contract": quality_contract,
        "task_classifier_keywords": CAPABILITY_PATTERNS,
    }
    _json_write(_model_path(paths), model)
    _json_write(_rules_path(paths), rules_payload)
    if write_report:
        _json_write(_latest_report_path(paths), model)
        stamped = paths.reports / "mini_model" / f"mini_model_{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
        _json_write(stamped, model)
        model["outputs"]["stamped_report"] = str(stamped)

    if write_memory:
        memory_id = store.add_memory(
            MemoryRecord(
                type="fact",
                project=project,
                source="mini-model",
                confidence=0.86,
                text=(
                    f"Cevita Mini Model updated; rules={len(rules)}; "
                    f"quality_contract={len(quality_contract['before_delivery'])}; "
                    f"agent_interfaces={','.join(k for k, v in agents.items() if v.get('configured')) or 'none'}; "
                    f"engine={compute.get('mode', compute.get('default_engine'))}; "
                    f"gpu_active={bool(compute.get('gpu_backend_active'))}."
                ),
                metadata={"model_path": str(_model_path(paths)), "rules_path": str(_rules_path(paths)), "reason": reason},
            )
        )
        model["memory_id"] = memory_id
    audit_id = store.write_audit(
        event="mini_model.update",
        action="model.update",
        target=str(_model_path(paths)),
        risk_level="L0",
        result="ok",
        reason=f"Local Cevita mini model updated: {reason}.",
        evidence=[str(_model_path(paths)), str(_rules_path(paths)), str(_latest_report_path(paths))],
    )
    model["audit_id"] = audit_id
    _json_write(_model_path(paths), model)
    return model


def mini_model_status(paths: CevitaPaths, *, refresh_if_missing: bool = True) -> dict[str, Any]:
    if not _model_path(paths).exists() and refresh_if_missing:
        return update_mini_model(paths, reason="status-refresh", write_memory=False)
    model = _json_read(_model_path(paths), {})
    if not model:
        return {"ok": False, "reason": "mini model has not been built yet", "model_path": str(_model_path(paths))}
    model["ok"] = True
    return model


def assess_task(paths: CevitaPaths, *, task: str, project: str = "global", limit: int = 8) -> dict[str, Any]:
    model = mini_model_status(paths)
    scores = _score_capabilities(task)
    matched = []
    for rule in model.get("rules", []):
        capability = rule.get("capability")
        if capability in scores or len(matched) < 3:
            matched.append(rule)
        if len(matched) >= limit:
            break
    permission_probe = None
    if any(cap in scores for cap in ["permission", "installer", "cleanup"]):
        result = permission_preflight(["file.read"], paths=[str(paths.home)], cevita_paths=paths)
        permission_probe = result.__dict__
    return {
        "ok": True,
        "checked_at": utc_now(),
        "project": project,
        "task": task,
        "matched_capabilities": dict(scores),
        "recommended_rules": matched[:limit],
        "quality_contract": model.get("quality_contract", {}),
        "truth_boundary": model.get("truth_boundary"),
        "permission_probe": permission_probe,
    }


def run_idle_evolution_cycle(
    paths: CevitaPaths,
    *,
    project: str = "cevita",
    project_root: str | None = None,
    roots: list[str] | None = None,
    execute: bool = True,
    force: bool = False,
    learning_limit: int = 2,
    write_report: bool = True,
    local_compute_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    store = CevitaStore(paths)
    store.init()
    previous = mini_model_status(paths, refresh_if_missing=False)
    previous_at = previous.get("updated_at") if previous.get("ok") else None
    now_ts = time.time()
    last_ts = 0.0
    if previous_at:
        try:
            last_ts = datetime.fromisoformat(str(previous_at).replace("Z", "+00:00")).timestamp()
        except ValueError:
            last_ts = 0.0
    if not force and last_ts and now_ts - last_ts < 600:
        return {
            "ok": True,
            "mode": "skipped_recent",
            "reason": "Mini model was updated less than 10 minutes ago.",
            "last_updated_at": previous_at,
            "model_path": str(_model_path(paths)),
        }

    privacy = privacy_status(paths)
    compute = local_compute_override or local_compute_status(paths, policy={"local_compute": privacy.get("local_compute", {})})
    write_local_compute_report(paths, compute)
    model = update_mini_model(
        paths,
        project=project,
        project_root=project_root,
        reason="idle-evolution",
        write_report=write_report,
        local_compute_override=compute,
    )
    evolution = run_evolution_cycle(paths, project=project, execute=execute, learning_limit=learning_limit, write_report=write_report)
    cleanup = audit_cleanup(paths, project_root=project_root or str(paths.home)) if project_root else None
    tree = export_memory_tree(paths)
    payload = {
        "ok": True,
        "checked_at": utc_now(),
        "mode": "executed_safe_local_steps" if execute else "planned_only",
        "project": project,
        "truth_boundary": "Idle evolution updates local Cevita mini-model, rules, memory tree, learning queue and reports. GPU is used only when owner consent, idle checks and a real local backend are present. It does not read private content or retrain base LLM weights.",
        "local_compute": {
            "mode": compute.get("mode"),
            "cpu_resident_active": compute.get("cpu_resident_active"),
            "gpu_detected": compute.get("gpu_detected"),
            "gpu_idle_learning_allowed": compute.get("gpu_idle_learning_allowed"),
            "gpu_backend_available": compute.get("gpu_backend_available"),
            "gpu_backend_active": compute.get("gpu_backend_active"),
            "blocked_reasons": compute.get("idle", {}).get("blocked_reasons", []),
        },
        "gpu_enhancement": {
            "status": "active" if compute.get("gpu_backend_active") else "inactive",
            "reason": "eligible_idle_backend" if compute.get("gpu_backend_active") else "cpu_only_or_waiting_for_consent_idle_backend",
            "allowed_tasks": compute.get("idle", {}).get("policy", {}).get("allowed_gpu_tasks", []),
        },
        "mini_model": {
            "version": model.get("version"),
            "rules": len(model.get("rules", [])),
            "model_path": model.get("outputs", {}).get("model"),
            "rules_path": model.get("outputs", {}).get("rules"),
        },
        "evolution_cycle": {
            "mode": evolution.get("mode"),
            "planned_count": evolution.get("planned_count"),
            "executed": evolution.get("executed", []),
            "backlog_file": evolution.get("backlog_file"),
        },
        "cleanup_audit": cleanup,
        "memory_tree": tree,
    }
    report_path = paths.reports / "mini_model" / "idle_evolution_latest.json"
    _json_write(report_path, payload)
    payload["report_path"] = str(report_path)
    memory_id = store.add_memory(
        MemoryRecord(
            type="fact",
            project=project,
            source="idle-evolution",
            confidence=0.84,
            text=(
                f"Cevita idle evolution cycle completed; mode={payload['mode']}; "
                f"mini_model_rules={payload['mini_model']['rules']}; tree={tree.get('output_path')}."
            ),
            metadata={"report_path": str(report_path), "model_path": payload["mini_model"].get("model_path")},
        )
    )
    payload["memory_id"] = memory_id
    return payload

from __future__ import annotations

"""Cevita MCP stdio server.

The server implements the JSON-RPC methods Codex-style MCP clients need:
initialize, notifications/initialized, tools/list, tools/call, and ping.
It intentionally avoids external SDK dependencies so the local Cevita Agent
can keep working on an offline office computer after installation.
"""

import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any, Callable

from . import __version__
from .asset_registry import (
    register_software_asset,
    scan_software_assets,
    search_software_assets,
)
from .cleanup import audit_cleanup, run_cleanup
from .config import CevitaPaths
from .context import build_startup_pack
from .delivery_protocol import audit_delivery_protocol
from .evolution_cycle import run_evolution_cycle
from .graph_export import export_neuron_graph
from .learning import learn_correction
from .learning_vault import (
    benchmark_status,
    create_learning_plan,
    fetch_url,
    ingest_text,
    init_learning_vault,
    process_learning_queue,
    sync_benchmark_learning,
)
from .life_kernel import audit_life_kernel, life_tick
from .local_compute import local_compute_status, write_local_compute_report
from .licensing import (
    activation_request,
    commercial_activate_license,
    commercial_activate_online,
    commercial_customer_status,
    commercial_customer_upsert,
    commercial_order_create,
    commercial_order_renew,
    commercial_order_status,
    commercial_payment_record,
    enforce_license,
    issuer_status,
    read_license_policy,
    license_status,
    machine_fingerprint,
    revoke_license,
    sync_revocations,
    write_license_policy,
)
from .update import check_for_update, download_update, write_update_manifest
from .permissions import preflight
from .privacy import privacy_status, set_idle_gpu_learning_consent
from .onboarding import create_onboarding_consent, import_onboarding_history
from .permission_requests import (
    approve_permission_request,
    create_permission_request,
    deny_permission_request,
    permission_request_status,
    prompt_permission_request,
)
from .problem_loop import problem_loop_status, promote_problem, record_problem, verify_problem
from .quality_gate import audit_deliverables
from .memory_tree import export_memory_tree
from .mini_model import assess_task, mini_model_status, run_idle_evolution_cycle, update_mini_model
from .resident import resident_status, resident_tick
from .self_check import run_self_check
from .self_evolution import audit_self_evolution
from .store import MemoryRecord, CevitaStore
from .system_diagnostics import audit_system_noise
from .text_normalizer import normalize_chairman_text


PROTOCOL_VERSION = "2024-11-05"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def _json_schema(
    properties: dict[str, Any],
    required: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": required or [],
    }


def _string(description: str, default: str | None = None) -> dict[str, Any]:
    schema: dict[str, Any] = {"type": "string", "description": description}
    if default is not None:
        schema["default"] = default
    return schema


def _number(description: str, default: float | None = None) -> dict[str, Any]:
    schema: dict[str, Any] = {"type": "number", "description": description}
    if default is not None:
        schema["default"] = default
    return schema


def _integer(description: str, default: int | None = None, minimum: int | None = None) -> dict[str, Any]:
    schema: dict[str, Any] = {"type": "integer", "description": description}
    if default is not None:
        schema["default"] = default
    if minimum is not None:
        schema["minimum"] = minimum
    return schema


def _bool(description: str, default: bool | None = None) -> dict[str, Any]:
    schema: dict[str, Any] = {"type": "boolean", "description": description}
    if default is not None:
        schema["default"] = default
    return schema


def _string_array(description: str) -> dict[str, Any]:
    return {"type": "array", "description": description, "items": {"type": "string"}}


def _paths(arguments: dict[str, Any] | None = None) -> CevitaPaths:
    arguments = arguments or {}
    return CevitaPaths.from_home(arguments.get("home") or os.environ.get("CEVITA_HOME") or os.environ.get("CEVITA_HOME"))


def _store(arguments: dict[str, Any] | None = None) -> CevitaStore:
    store = CevitaStore(_paths(arguments))
    store.init()
    return store


def _public_memory(row: dict[str, Any]) -> dict[str, Any]:
    metadata = row.get("metadata_json")
    if isinstance(metadata, str):
        try:
            row["metadata"] = json.loads(metadata)
        except json.JSONDecodeError:
            row["metadata"] = {}
        row.pop("metadata_json", None)
    return row


def _memory_counts(store: CevitaStore) -> dict[str, int]:
    with store.connect() as conn:
        rows = conn.execute("select type, count(*) as count from memory group by type").fetchall()
        edge_count = conn.execute("select count(*) as count from edges").fetchone()["count"]
        audit_count = conn.execute("select count(*) as count from audit").fetchone()["count"]
    counts = {row["type"]: int(row["count"]) for row in rows}
    counts["edges"] = int(edge_count)
    counts["audit"] = int(audit_count)
    return counts


def tool_health(arguments: dict[str, Any]) -> dict[str, Any]:
    store = _store(arguments)
    paths = store.paths
    return {
        "ok": True,
        "server": "cevita-mcp",
        "version": __version__,
        "home": str(paths.home),
        "kernel": str(paths.global_kernel),
        "counts": _memory_counts(store),
    }


def tool_get_startup_context(arguments: dict[str, Any]) -> dict[str, Any]:
    paths = _paths(arguments)
    store = CevitaStore(paths)
    store.init()
    recent_limit = int(arguments.get("recent_limit", 8))
    pack = build_startup_pack(
        paths,
        project=arguments.get("project"),
        task_text=str(arguments.get("task", "")),
        cwd=arguments.get("cwd"),
        recent_limit=recent_limit,
    )
    report_path: str | None = None
    if bool(arguments.get("write_report", True)):
        report = paths.reports / "startup_context_mcp.md"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(pack, encoding="utf-8-sig", newline="\n")
        report_path = str(report)
    audit_id = store.write_audit(
        event="mcp.startup_context",
        action="memory.search",
        target=str(paths.home),
        risk_level="L0",
        result="ok",
        reason="startup context requested through MCP",
        evidence=[report_path] if report_path else [],
    )
    return {
        "ok": True,
        "startup_context": pack,
        "report_path": report_path,
        "audit_id": audit_id,
    }


def tool_search_memory(arguments: dict[str, Any]) -> dict[str, Any]:
    query = str(arguments.get("query", "")).strip()
    if not query:
        raise ValueError("query is required")
    store = _store(arguments)
    rows = store.search_memory(
        query=query,
        project=arguments.get("project"),
        limit=int(arguments.get("limit", 10)),
        type_=arguments.get("type"),
    )
    audit_id = store.write_audit(
        event="mcp.memory.search",
        action="memory.search",
        target=query,
        risk_level="L0",
        result="ok",
        reason="memory searched through MCP",
        evidence=[row["id"] for row in rows if row.get("id")],
    )
    return {"ok": True, "query": query, "results": [_public_memory(dict(row)) for row in rows], "audit_id": audit_id}


def tool_add_memory(arguments: dict[str, Any]) -> dict[str, Any]:
    text = str(arguments.get("text", "")).strip()
    if not text:
        raise ValueError("text is required")
    store = _store(arguments)
    memory_type = str(arguments.get("type", "note"))
    if memory_type not in {"lesson", "correction", "fact", "decision", "note"}:
        raise ValueError("type must be one of lesson, correction, fact, decision, note")
    memory_id = store.add_memory(
        MemoryRecord(
            type=memory_type,
            project=str(arguments.get("project", "global")),
            text=text,
            source=str(arguments.get("source", "mcp")),
            confidence=float(arguments.get("confidence", 0.8)),
            metadata=arguments.get("metadata") if isinstance(arguments.get("metadata"), dict) else None,
        )
    )
    audit_id = store.write_audit(
        event="mcp.memory.add",
        action="memory.add",
        target=memory_id,
        risk_level="L1",
        result="ok",
        reason=f"{memory_type} memory added through MCP",
        evidence=[memory_id],
    )
    return {"ok": True, "memory_id": memory_id, "audit_id": audit_id}


def tool_permission_preflight(arguments: dict[str, Any]) -> dict[str, Any]:
    actions = arguments.get("actions")
    if not isinstance(actions, list) or not actions:
        raise ValueError("actions must be a non-empty string array")
    paths = arguments.get("paths", [])
    if not isinstance(paths, list):
        raise ValueError("paths must be a string array")
    result = preflight(
        [str(action) for action in actions],
        paths=[str(path) for path in paths],
        cevita_paths=_paths(arguments),
    )
    store = _store(arguments)
    audit_id = store.write_audit(
        event="mcp.permission.preflight",
        action="permission.preflight",
        target=";".join(str(path) for path in paths),
        risk_level=result.risk_level,
        result="allowed" if result.allowed else "blocked",
        reason=result.reason,
        evidence=[*map(str, actions), *map(str, paths)],
    )
    return {"ok": True, "preflight": result.__dict__, "audit_id": audit_id}


def tool_permission_request(arguments: dict[str, Any]) -> dict[str, Any]:
    actions = arguments.get("actions")
    if not isinstance(actions, list) or not actions:
        raise ValueError("actions must be a non-empty string array")
    paths = arguments.get("paths", [])
    if not isinstance(paths, list):
        raise ValueError("paths must be a string array")
    payload = create_permission_request(
        _paths(arguments),
        actions=[str(action) for action in actions],
        target_paths=[str(path) for path in paths],
        purpose=str(arguments.get("purpose", "") or ""),
        requester=str(arguments.get("requester", "mcp") or "mcp"),
        minutes=int(arguments.get("minutes", 30) or 30),
    )
    if bool(arguments.get("prompt", False)):
        payload["prompt_result"] = prompt_permission_request(
            _paths(arguments),
            request_id=payload["request"]["request_id"],
            minutes=int(arguments.get("approve_minutes", 60) or 60),
            no_gui=bool(arguments.get("no_gui", False)),
        )
    return payload


def tool_permission_request_status(arguments: dict[str, Any]) -> dict[str, Any]:
    return permission_request_status(_paths(arguments), request_id=str(arguments.get("request_id", "") or ""))


def tool_permission_approve(arguments: dict[str, Any]) -> dict[str, Any]:
    request_id = str(arguments.get("request_id", "") or "")
    if not request_id:
        raise ValueError("request_id is required")
    return approve_permission_request(
        _paths(arguments),
        request_id=request_id,
        password=str(arguments.get("password", "") or ""),
        minutes=int(arguments.get("minutes", 60) or 60),
        note=str(arguments.get("note", "") or ""),
    )


def tool_permission_deny(arguments: dict[str, Any]) -> dict[str, Any]:
    request_id = str(arguments.get("request_id", "") or "")
    if not request_id:
        raise ValueError("request_id is required")
    return deny_permission_request(
        _paths(arguments),
        request_id=request_id,
        reason=str(arguments.get("reason", "") or ""),
    )


def tool_permission_prompt(arguments: dict[str, Any]) -> dict[str, Any]:
    request_id = str(arguments.get("request_id", "") or "")
    if not request_id:
        raise ValueError("request_id is required")
    return prompt_permission_request(
        _paths(arguments),
        request_id=request_id,
        password=str(arguments.get("password", "") or ""),
        minutes=int(arguments.get("minutes", 60) or 60),
        no_gui=bool(arguments.get("no_gui", False)),
    )


def tool_normalize_text(arguments: dict[str, Any]) -> dict[str, Any]:
    text = str(arguments.get("text", "")).strip()
    if not text:
        raise ValueError("text is required")
    return normalize_chairman_text(
        text,
        force_cevita_context=bool(arguments.get("force_cevita_context", False)),
    ).to_dict()


def tool_learn_correction(arguments: dict[str, Any]) -> dict[str, Any]:
    problem = str(arguments.get("problem", "")).strip()
    correction = str(arguments.get("chairman_correction", "")).strip()
    rule = str(arguments.get("new_rule", "")).strip()
    if not problem or not correction or not rule:
        raise ValueError("problem, chairman_correction and new_rule are required")
    store = _store(arguments)
    payload = learn_correction(
        store,
        project=str(arguments.get("project", "global")),
        problem=problem,
        chairman_correction=correction,
        new_rule=rule,
        source=str(arguments.get("source", "mcp-chairman-correction")),
    )
    return {"ok": True, **payload}


def tool_export_neuron_graph(arguments: dict[str, Any]) -> dict[str, Any]:
    store = _store(arguments)
    paths = store.paths
    output_path = arguments.get("output_path") or arguments.get("visualizer_graph_path")
    exported = export_neuron_graph(
        paths,
        project=arguments.get("project"),
        limit=int(arguments.get("limit", 40)),
        output_path=output_path,
    )
    audit_id = store.write_audit(
        event="mcp.neuron_graph.export",
        action="memory.search",
        target=str(paths.home),
        risk_level="L0",
        result="ok",
        reason="neuron graph exported through MCP",
        evidence=[node["id"] for node in exported["graph"]["nodes"][1:]],
    )
    return {"ok": True, **exported, "audit_id": audit_id}


def tool_memory_tree_export(arguments: dict[str, Any]) -> dict[str, Any]:
    store = _store(arguments)
    exported = export_memory_tree(
        store.paths,
        output_path=arguments.get("output_path"),
        limit=int(arguments.get("limit", 240)),
    )
    audit_id = store.write_audit(
        event="mcp.memory_tree.export",
        action="memory.search",
        target=str(exported.get("output_path", "")),
        risk_level="L0",
        result="ok",
        reason="Resident memory tree exported through MCP",
        evidence=[str(exported.get("output_path", ""))],
    )
    return {"ok": True, **exported, "audit_id": audit_id}


def tool_privacy_status(arguments: dict[str, Any]) -> dict[str, Any]:
    return privacy_status(_paths(arguments))


def tool_resident_tick(arguments: dict[str, Any]) -> dict[str, Any]:
    roots = arguments.get("roots", [])
    if roots and not isinstance(roots, list):
        raise ValueError("roots must be a string array")
    return resident_tick(
        _paths(arguments),
        roots=[str(root) for root in roots],
        write_memory=bool(arguments.get("write_memory", True)),
        export_tree=bool(arguments.get("export_tree", True)),
    )


def tool_resident_status(arguments: dict[str, Any]) -> dict[str, Any]:
    return resident_status(_paths(arguments))


def tool_self_check(arguments: dict[str, Any]) -> dict[str, Any]:
    return run_self_check(
        _paths(arguments),
        project_root=arguments.get("project_root"),
        write_report=bool(arguments.get("write_report", True)),
    )


def tool_delivery_protocol(arguments: dict[str, Any]) -> dict[str, Any]:
    return audit_delivery_protocol(
        _paths(arguments),
        task=str(arguments.get("task", "") or ""),
        project_root=str(arguments.get("project_root", "") or "") or None,
        write_report=bool(arguments.get("write_report", True)),
    )


def tool_self_evolution_status(arguments: dict[str, Any]) -> dict[str, Any]:
    return audit_self_evolution(
        _paths(arguments),
        write_report=bool(arguments.get("write_report", True)),
    )


def tool_mini_model_status(arguments: dict[str, Any]) -> dict[str, Any]:
    return mini_model_status(
        _paths(arguments),
        refresh_if_missing=bool(arguments.get("refresh_if_missing", True)),
    )


def tool_mini_model_update(arguments: dict[str, Any]) -> dict[str, Any]:
    return update_mini_model(
        _paths(arguments),
        project=str(arguments.get("project", "cevita") or "cevita"),
        project_root=str(arguments.get("project_root", "") or "") or None,
        reason=str(arguments.get("reason", "mcp") or "mcp"),
        write_report=bool(arguments.get("write_report", True)),
        write_memory=bool(arguments.get("write_memory", True)),
    )


def tool_task_self_check(arguments: dict[str, Any]) -> dict[str, Any]:
    task = str(arguments.get("task", "") or "").strip()
    if not task:
        raise ValueError("task is required")
    return assess_task(
        _paths(arguments),
        task=task,
        project=str(arguments.get("project", "global") or "global"),
        limit=int(arguments.get("limit", 8) or 8),
    )


def tool_idle_evolution_cycle(arguments: dict[str, Any]) -> dict[str, Any]:
    roots = arguments.get("roots", [])
    if roots and not isinstance(roots, list):
        raise ValueError("roots must be a string array")
    return run_idle_evolution_cycle(
        _paths(arguments),
        project=str(arguments.get("project", "cevita") or "cevita"),
        project_root=str(arguments.get("project_root", "") or "") or None,
        roots=[str(root) for root in roots],
        execute=bool(arguments.get("execute", True)),
        force=bool(arguments.get("force", False)),
        learning_limit=int(arguments.get("learning_limit", 2) or 2),
        write_report=bool(arguments.get("write_report", True)),
    )


def tool_local_compute_status(arguments: dict[str, Any]) -> dict[str, Any]:
    paths = _paths(arguments)
    privacy = privacy_status(paths)
    payload = local_compute_status(paths, policy={"local_compute": privacy.get("local_compute", {})})
    if bool(arguments.get("write_report", True)):
        payload["report_path"] = write_local_compute_report(paths, payload)
    return payload


def tool_idle_gpu_consent(arguments: dict[str, Any]) -> dict[str, Any]:
    paths = _paths(arguments)
    allowed = bool(arguments.get("allowed", False))
    from .store import utc_now

    policy = set_idle_gpu_learning_consent(paths, allowed=allowed, answered_at=utc_now())
    privacy = privacy_status(paths)
    compute = local_compute_status(paths, policy={"local_compute": privacy.get("local_compute", {})})
    compute["report_path"] = write_local_compute_report(paths, compute)
    return {
        "ok": True,
        "idle_gpu_learning_allowed": bool(policy.get("local_compute", {}).get("gpu_idle_learning_allowed")),
        "policy_file": str(paths.resident_policy),
        "local_compute": compute,
    }


def tool_life_status(arguments: dict[str, Any]) -> dict[str, Any]:
    return audit_life_kernel(
        _paths(arguments),
        event=str(arguments.get("event", "mcp-audit")),
        outcome=str(arguments.get("outcome", "ok")),
        task=str(arguments.get("task", "")),
        write_report=bool(arguments.get("write_report", True)),
    )


def tool_life_tick(arguments: dict[str, Any]) -> dict[str, Any]:
    event = str(arguments.get("event", "")).strip()
    if not event:
        raise ValueError("event is required")
    return life_tick(
        _paths(arguments),
        event=event,
        outcome=str(arguments.get("outcome", "ok")),
        task=str(arguments.get("task", "")),
        write_report=bool(arguments.get("write_report", True)),
        write_memory=bool(arguments.get("write_memory", True)),
    )


def tool_evolution_cycle(arguments: dict[str, Any]) -> dict[str, Any]:
    return run_evolution_cycle(
        _paths(arguments),
        project=str(arguments.get("project", "cevita") or "cevita"),
        execute=bool(arguments.get("execute", False)),
        learning_limit=int(arguments.get("learning_limit", 3)),
        write_report=bool(arguments.get("write_report", True)),
    )


def tool_problem_loop_status(arguments: dict[str, Any]) -> dict[str, Any]:
    return problem_loop_status(
        _paths(arguments),
        project=str(arguments.get("project", "cevita") or "cevita"),
        write_report=bool(arguments.get("write_report", True)),
    )


def tool_problem_record(arguments: dict[str, Any]) -> dict[str, Any]:
    title = str(arguments.get("title", "")).strip()
    detail = str(arguments.get("detail", "")).strip()
    if not title or not detail:
        raise ValueError("title and detail are required")
    evidence = arguments.get("evidence", [])
    if not isinstance(evidence, list):
        evidence = [str(evidence)]
    return record_problem(
        _paths(arguments),
        project=str(arguments.get("project", "cevita") or "cevita"),
        title=title,
        detail=detail,
        source=str(arguments.get("source", "manual") or "manual"),
        severity=str(arguments.get("severity", "medium") or "medium"),
        evidence=[str(item) for item in evidence],
        expected_rule=str(arguments.get("expected_rule", "") or ""),
    )


def tool_problem_promote(arguments: dict[str, Any]) -> dict[str, Any]:
    problem_id = str(arguments.get("problem_id", "")).strip()
    correction = str(arguments.get("chairman_correction", "")).strip()
    rule = str(arguments.get("new_rule", "")).strip()
    if not problem_id or not correction or not rule:
        raise ValueError("problem_id, chairman_correction and new_rule are required")
    return promote_problem(
        _paths(arguments),
        problem_id=problem_id,
        chairman_correction=correction,
        new_rule=rule,
        project=str(arguments.get("project", "cevita") or "cevita"),
        gate=str(arguments.get("gate", "") or ""),
    )


def tool_problem_verify(arguments: dict[str, Any]) -> dict[str, Any]:
    problem_id = str(arguments.get("problem_id", "")).strip()
    method = str(arguments.get("method", "")).strip()
    if not problem_id or not method:
        raise ValueError("problem_id and method are required")
    evidence = arguments.get("evidence", [])
    if not isinstance(evidence, list):
        evidence = [str(evidence)]
    return verify_problem(
        _paths(arguments),
        problem_id=problem_id,
        passed=bool(arguments.get("passed", False)),
        method=method,
        evidence=[str(item) for item in evidence],
        notes=str(arguments.get("notes", "") or ""),
    )


def tool_license_fingerprint(arguments: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "machine_fingerprint": machine_fingerprint()}


def tool_license_status(arguments: dict[str, Any]) -> dict[str, Any]:
    return license_status(_paths(arguments))


def tool_license_policy(arguments: dict[str, Any]) -> dict[str, Any]:
    write = bool(arguments.get("write", False))
    if write:
        return write_license_policy(
            _paths(arguments),
            require_license=bool(arguments.get("require_license", False)),
            edition=str(arguments.get("edition", "tester") or "tester"),
            activation_customer=str(arguments.get("activation_customer", "") or ""),
            source=str(arguments.get("source", "mcp") or "mcp"),
            reason=str(arguments.get("reason", "") or ""),
        )
    return {"ok": True, "policy": read_license_policy(_paths(arguments))}


def tool_license_request(arguments: dict[str, Any]) -> dict[str, Any]:
    return activation_request(
        _paths(arguments),
        customer=str(arguments.get("customer", "") or ""),
        plan=str(arguments.get("plan", "tester") or "tester"),
        write=bool(arguments.get("write", True)),
    )


def tool_license_enforce(arguments: dict[str, Any]) -> dict[str, Any]:
    required = arguments.get("required")
    return enforce_license(
        _paths(arguments),
        required=bool(required) if required is not None else None,
    )


def tool_license_issuer_status(arguments: dict[str, Any]) -> dict[str, Any]:
    customer = arguments.get("customer")
    return issuer_status(_paths(arguments), customer=str(customer) if customer else None)


def tool_license_revoke(arguments: dict[str, Any]) -> dict[str, Any]:
    return revoke_license(
        _paths(arguments),
        license_id=str(arguments.get("license_id", "")),
        reason=str(arguments.get("reason", "") or ""),
        actor=str(arguments.get("actor", "issuer") or "issuer"),
    )


def tool_license_sync_revocations(arguments: dict[str, Any]) -> dict[str, Any]:
    return sync_revocations(
        _paths(arguments),
        url=str(arguments.get("url", "")),
        timeout=float(arguments.get("timeout", 10.0) or 10.0),
    )


def tool_license_order_create(arguments: dict[str, Any]) -> dict[str, Any]:
    return commercial_order_create(
        _paths(arguments),
        customer=str(arguments.get("customer", "")),
        order_id=str(arguments.get("order_id", "") or ""),
        customer_id=str(arguments.get("customer_id", "") or ""),
        plan=str(arguments.get("plan", "commercial") or "commercial"),
        seats=int(arguments.get("seats", 1) or 1),
        email=str(arguments.get("email", "") or ""),
        amount_due=float(arguments.get("amount_due", 0) or 0),
        currency=str(arguments.get("currency", "USD") or "USD"),
        expires_at=arguments.get("expires_at"),
        features=[str(item) for item in arguments.get("features", [])] if isinstance(arguments.get("features"), list) else None,
        payment_ref=str(arguments.get("payment_ref", "") or ""),
        notes=str(arguments.get("notes", "") or ""),
        status=str(arguments.get("status", "active") or "active"),
        activation_key=str(arguments.get("activation_key", "") or ""),
    )


def tool_license_customer_upsert(arguments: dict[str, Any]) -> dict[str, Any]:
    return commercial_customer_upsert(
        _paths(arguments),
        customer_id=str(arguments.get("customer_id", "") or ""),
        name=str(arguments.get("name", "") or ""),
        email=str(arguments.get("email", "") or ""),
        company=str(arguments.get("company", "") or ""),
        phone=str(arguments.get("phone", "") or ""),
        status=str(arguments.get("status", "active") or "active"),
        notes=str(arguments.get("notes", "") or ""),
    )


def tool_license_customer_status(arguments: dict[str, Any]) -> dict[str, Any]:
    return commercial_customer_status(
        _paths(arguments),
        customer_id=str(arguments.get("customer_id", "") or ""),
        email=str(arguments.get("email", "") or ""),
    )


def tool_license_order_status(arguments: dict[str, Any]) -> dict[str, Any]:
    order_id = arguments.get("order_id")
    customer = arguments.get("customer")
    return commercial_order_status(
        _paths(arguments),
        order_id=str(order_id) if order_id else None,
        customer=str(customer) if customer else None,
    )


def tool_license_payment_record(arguments: dict[str, Any]) -> dict[str, Any]:
    return commercial_payment_record(
        _paths(arguments),
        order_id=str(arguments.get("order_id", "")),
        amount=float(arguments.get("amount", 0) or 0),
        currency=str(arguments.get("currency", "USD") or "USD"),
        provider=str(arguments.get("provider", "manual") or "manual"),
        payment_ref=str(arguments.get("payment_ref", "") or ""),
        status=str(arguments.get("status", "paid") or "paid"),
        notes=str(arguments.get("notes", "") or ""),
        received_at=arguments.get("received_at"),
    )


def tool_license_order_renew(arguments: dict[str, Any]) -> dict[str, Any]:
    seats_value = arguments.get("seats")
    return commercial_order_renew(
        _paths(arguments),
        order_id=str(arguments.get("order_id", "")),
        seats=int(seats_value) if seats_value is not None else None,
        expires_at=arguments.get("expires_at"),
        status=str(arguments.get("status", "active") or "active"),
        notes=str(arguments.get("notes", "") or ""),
    )


def tool_license_commercial_activate(arguments: dict[str, Any]) -> dict[str, Any]:
    return commercial_activate_license(
        _paths(arguments),
        order_id=str(arguments.get("order_id", "")),
        activation_request_source=json.dumps(arguments.get("activation_request"), ensure_ascii=False)
        if isinstance(arguments.get("activation_request"), dict)
        else str(arguments.get("activation_request", "")),
        private_key_file=str(arguments.get("private_key", "") or "") or None,
        license_id=str(arguments.get("license_id", "") or ""),
        output_file=str(arguments.get("out", "") or "") or None,
        expires_at=arguments.get("expires_at"),
        features=[str(item) for item in arguments.get("features", [])] if isinstance(arguments.get("features"), list) else None,
    )


def tool_license_online_activate(arguments: dict[str, Any]) -> dict[str, Any]:
    return commercial_activate_online(
        _paths(arguments),
        server_url=str(arguments.get("server_url", "") or ""),
        order_id=str(arguments.get("order_id", "") or ""),
        activation_key=str(arguments.get("activation_key", "") or ""),
        customer=str(arguments.get("customer", "") or ""),
        plan=str(arguments.get("plan", "commercial") or "commercial"),
        timeout=float(arguments.get("timeout", 20.0) or 20.0),
    )


def tool_update_check(arguments: dict[str, Any]) -> dict[str, Any]:
    return check_for_update(
        str(arguments.get("manifest", "") or ""),
        current_version=str(arguments.get("current_version", __version__) or __version__),
        timeout=float(arguments.get("timeout", 10.0) or 10.0),
    )


def tool_update_download(arguments: dict[str, Any]) -> dict[str, Any]:
    return download_update(
        _paths(arguments),
        str(arguments.get("manifest", "") or ""),
        out_dir=str(arguments.get("out_dir", "") or "") or None,
        current_version=str(arguments.get("current_version", __version__) or __version__),
        timeout=float(arguments.get("timeout", 30.0) or 30.0),
    )


def tool_update_manifest(arguments: dict[str, Any]) -> dict[str, Any]:
    return write_update_manifest(
        package_path=str(arguments.get("package", "") or ""),
        version=str(arguments.get("version", "") or ""),
        download_url=str(arguments.get("download_url", "") or ""),
        out=str(arguments.get("out", "") or ""),
        mandatory=bool(arguments.get("mandatory", False)),
        min_supported_version=str(arguments.get("min_supported_version", "") or ""),
        release_notes=str(arguments.get("release_notes", "") or ""),
        package_type=str(arguments.get("package_type", "zip") or "zip"),
    )


def tool_cleanup_audit(arguments: dict[str, Any]) -> dict[str, Any]:
    return audit_cleanup(
        _paths(arguments),
        project_root=arguments.get("project_root"),
        archive_root=arguments.get("archive_root"),
        min_age_days=float(arguments.get("min_age_days", 0)),
        include_system_temp=bool(arguments.get("include_system_temp", False)),
        include_heavy_dev=bool(arguments.get("include_heavy_dev", False)),
        include_c_drive_steward=bool(arguments.get("include_c_drive_steward", True)),
        min_c_drive_free_gb=float(arguments.get("min_c_drive_free_gb", 20.0)),
        write_report=bool(arguments.get("write_report", True)),
    )


def tool_cleanup_run(arguments: dict[str, Any]) -> dict[str, Any]:
    return run_cleanup(
        _paths(arguments),
        project_root=arguments.get("project_root"),
        archive_root=arguments.get("archive_root"),
        min_age_days=float(arguments.get("min_age_days", 0)),
        include_system_temp=bool(arguments.get("include_system_temp", False)),
        include_heavy_dev=bool(arguments.get("include_heavy_dev", False)),
        include_c_drive_steward=bool(arguments.get("include_c_drive_steward", True)),
        min_c_drive_free_gb=float(arguments.get("min_c_drive_free_gb", 20.0)),
        execute=bool(arguments.get("execute", False)),
        move_generated=bool(arguments.get("move_generated", False)),
    )


def tool_learning_vault_audit(arguments: dict[str, Any]) -> dict[str, Any]:
    paths = _paths(arguments)
    store = _store(arguments)
    payload = init_learning_vault(paths)
    audit_id = store.write_audit(
        event="mcp.learning_vault.audit",
        action="system.self_check",
        target=str(paths.vault),
        risk_level="L0",
        result="ok" if payload.get("ok") else "failed",
        reason="learning vault audited through MCP",
        evidence=[str(paths.vault_manifest)],
    )
    payload["audit_id"] = audit_id
    return payload


def tool_benchmark_status(arguments: dict[str, Any]) -> dict[str, Any]:
    return benchmark_status(_paths(arguments))


def tool_benchmark_sync(arguments: dict[str, Any]) -> dict[str, Any]:
    paths = _paths(arguments)
    store = _store(arguments)
    return sync_benchmark_learning(
        paths,
        store,
        project=str(arguments.get("project", "cevita")),
        task=str(arguments.get("task", "") or ""),
    )


def tool_learning_plan(arguments: dict[str, Any]) -> dict[str, Any]:
    task = str(arguments.get("task", "")).strip()
    if not task:
        raise ValueError("task is required")
    paths = _paths(arguments)
    store = _store(arguments)
    return create_learning_plan(
        paths,
        store,
        task=task,
        project=str(arguments.get("project", "global")),
        limit=int(arguments.get("limit", 8)),
    )


def tool_learning_process_queue(arguments: dict[str, Any]) -> dict[str, Any]:
    paths = _paths(arguments)
    store = _store(arguments)
    project = arguments.get("project")
    return process_learning_queue(
        paths,
        store,
        project=str(project) if project else None,
        limit=int(arguments.get("limit", 5)),
        dry_run=bool(arguments.get("dry_run", False)),
    )


def tool_learning_ingest_text(arguments: dict[str, Any]) -> dict[str, Any]:
    title = str(arguments.get("title", "")).strip()
    text = str(arguments.get("text", "")).strip()
    source = str(arguments.get("source", "")).strip()
    if not title or not text or not source:
        raise ValueError("title, text and source are required")
    paths = _paths(arguments)
    store = _store(arguments)
    tags = arguments.get("tags", [])
    if not isinstance(tags, list):
        tags = []
    return ingest_text(
        paths,
        store,
        title=title,
        text=text,
        source=source,
        project=str(arguments.get("project", "global")),
        tags=[str(tag) for tag in tags],
    )


def tool_learning_fetch_url(arguments: dict[str, Any]) -> dict[str, Any]:
    url = str(arguments.get("url", "")).strip()
    if not url:
        raise ValueError("url is required")
    paths = _paths(arguments)
    store = _store(arguments)
    tags = arguments.get("tags", [])
    if not isinstance(tags, list):
        tags = []
    return fetch_url(
        paths,
        store,
        url=url,
        project=str(arguments.get("project", "global")),
        title=arguments.get("title"),
        tags=[str(tag) for tag in tags],
        max_bytes=int(arguments.get("max_bytes", 2_000_000)),
    )


def tool_onboarding_consent(arguments: dict[str, Any]) -> dict[str, Any]:
    scopes = arguments.get("scopes", ["history_import"])
    if not isinstance(scopes, list):
        scopes = ["history_import"]
    return create_onboarding_consent(
        _paths(arguments),
        purpose=str(arguments.get("purpose", "") or "Build a local user habit and work-context profile for Cevita."),
        scopes=[str(scope) for scope in scopes],
        expires_hours=int(arguments.get("expires_hours", 24)),
        max_files=int(arguments.get("max_files", 200)),
        max_total_bytes=int(arguments.get("max_total_bytes", 5_000_000)),
    )


def tool_onboarding_import(arguments: dict[str, Any]) -> dict[str, Any]:
    roots = arguments.get("roots", [])
    if not isinstance(roots, list) or not roots:
        raise ValueError("roots must be a non-empty string array")
    return import_onboarding_history(
        _paths(arguments),
        roots=[str(root) for root in roots],
        consent_token=str(arguments.get("consent_token", "") or ""),
        project=str(arguments.get("project", "user-profile") or "user-profile"),
        max_files=int(arguments.get("max_files", 200)),
        max_bytes_per_file=int(arguments.get("max_bytes_per_file", 120_000)),
        max_total_bytes=int(arguments.get("max_total_bytes", 5_000_000)),
        dry_run=bool(arguments.get("dry_run", False)),
    )


def tool_asset_scan(arguments: dict[str, Any]) -> dict[str, Any]:
    paths = _paths(arguments)
    store = _store(arguments)
    return scan_software_assets(
        paths,
        store=store,
        write_memory=bool(arguments.get("write_memory", True)),
    )


def tool_asset_search(arguments: dict[str, Any]) -> dict[str, Any]:
    paths = _paths(arguments)
    store = _store(arguments)
    payload = search_software_assets(
        paths,
        query=str(arguments.get("query", "") or ""),
        category=arguments.get("category"),
        limit=int(arguments.get("limit", 10)),
    )
    audit_id = store.write_audit(
        event="mcp.software_assets.search",
        action="memory.search",
        target=str(arguments.get("query") or arguments.get("category") or "all"),
        risk_level="L0",
        result="ok",
        reason="software asset memory searched through MCP",
        evidence=[item["id"] for item in payload["results"]],
    )
    payload["audit_id"] = audit_id
    return payload


def tool_asset_add(arguments: dict[str, Any]) -> dict[str, Any]:
    name = str(arguments.get("name", "")).strip()
    if not name:
        raise ValueError("name is required")
    aliases = arguments.get("aliases", [])
    if not isinstance(aliases, list):
        aliases = []
    tags = arguments.get("tags", [])
    if not isinstance(tags, list):
        tags = []
    paths = _paths(arguments)
    store = _store(arguments)
    return register_software_asset(
        paths,
        store,
        name=name,
        category=str(arguments.get("category", "tool")),
        executable_path=str(arguments.get("path", "") or ""),
        aliases=[str(alias) for alias in aliases],
        tags=[str(tag) for tag in tags],
        version=str(arguments.get("version", "") or ""),
        notes=str(arguments.get("notes", "") or ""),
        source=str(arguments.get("source", "mcp") or "mcp"),
    )


def tool_quality_gate(arguments: dict[str, Any]) -> dict[str, Any]:
    file_paths = arguments.get("paths", [])
    if not isinstance(file_paths, list) or not file_paths:
        raise ValueError("paths must be a non-empty string array")
    required_terms = arguments.get("required_terms", [])
    if not isinstance(required_terms, list):
        required_terms = []
    strict = bool(arguments.get("strict", False))
    return audit_deliverables(
        _paths(arguments),
        [str(path) for path in file_paths],
        project=str(arguments.get("project", "global")),
        required_terms=[str(term) for term in required_terms],
        strict=strict,
        write_report=bool(arguments.get("write_report", True)),
    )


def tool_system_diagnostics(arguments: dict[str, Any]) -> dict[str, Any]:
    return audit_system_noise(
        _paths(arguments),
        write_report=bool(arguments.get("write_report", True)),
    )


_TOOL_SPECS: dict[str, dict[str, Any]] = {
    "cevita_health": {
        "description": "Check local cevita MCP server health, home path, version, memory counts, and Cevita availability.",
        "inputSchema": _json_schema({"home": _string("Optional cevita home folder override.")}),
        "handler": tool_health,
    },
    "cevita_get_startup_context": {
        "description": "Load the Cevita startup context: global kernel, project card, recent lessons, self-evolution loop, software assets and runtime checklist for a new Codex task.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Optional project key. If omitted, cevita detects the project."),
                "task": _string("Current user task or request.", ""),
                "cwd": _string("Current working directory for project detection."),
                "recent_limit": _integer("Number of recent memories to include.", 8, minimum=1),
                "write_report": _bool("Write startup context to reports/startup_context_mcp.md.", True),
            }
        ),
        "handler": tool_get_startup_context,
    },
    "cevita_search_memory": {
        "description": "Search persistent local cevita memory by query, project, type and limit.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "query": _string("Search text."),
                "project": _string("Optional project key."),
                "type": _string("Optional memory type: lesson, correction, fact, decision, or note."),
                "limit": _integer("Maximum results.", 10, minimum=1),
            },
            required=["query"],
        ),
        "handler": tool_search_memory,
    },
    "cevita_add_memory": {
        "description": "Add a structured memory record into local cevita storage and audit log.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "type": _string("Memory type: lesson, correction, fact, decision, or note.", "note"),
                "project": _string("Project key.", "global"),
                "text": _string("Memory text to store."),
                "source": _string("Source of this memory.", "mcp"),
                "confidence": _number("Confidence score from 0 to 1.", 0.8),
                "metadata": {"type": "object", "description": "Optional structured metadata."},
            },
            required=["text"],
        ),
        "handler": tool_add_memory,
    },
    "cevita_permission_preflight": {
        "description": "Explain permission state and unlock path before file, desktop, browser, email, or system actions.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "actions": _string_array("Action IDs such as file.read, file.write, desktop.control, email.send, system.install."),
                "paths": _string_array("Filesystem paths affected by the actions."),
            },
            required=["actions"],
        ),
        "handler": tool_permission_preflight,
    },
    "cevita_permission_request": {
        "description": "Create an auditable Cevita permission request that the user can approve or deny.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "actions": _string_array("Action IDs such as file.write, desktop.control, email.send or system.install."),
                "paths": _string_array("Filesystem paths or scopes affected by the actions."),
                "purpose": _string("Human-readable reason for the requested permission.", ""),
                "requester": _string("Requester label.", "mcp"),
                "minutes": _integer("Minutes before this pending request expires.", 30, minimum=1),
                "prompt": _bool("Try to show a local approve/deny prompt immediately.", False),
                "no_gui": _bool("Skip GUI and return CLI/MCP fallback instructions.", False),
                "approve_minutes": _integer("Minutes for grants created by prompt approval.", 60, minimum=1),
            },
            required=["actions"],
        ),
        "handler": tool_permission_request,
    },
    "cevita_permission_request_status": {
        "description": "List Cevita permission requests or inspect one request by ID.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "request_id": _string("Optional request ID to inspect.", ""),
            }
        ),
        "handler": tool_permission_request_status,
    },
    "cevita_permission_approve": {
        "description": "Approve a pending Cevita permission request and create matching capability grants.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "request_id": _string("Pending permission request ID."),
                "password": _string("Optional Cevita owner password for L2/L3/L4 requests.", ""),
                "minutes": _integer("Minutes the resulting grant remains active.", 60, minimum=1),
                "note": _string("Approval note.", ""),
            },
            required=["request_id"],
        ),
        "handler": tool_permission_approve,
    },
    "cevita_permission_deny": {
        "description": "Deny a pending Cevita permission request.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "request_id": _string("Pending permission request ID."),
                "reason": _string("Denial reason.", ""),
            },
            required=["request_id"],
        ),
        "handler": tool_permission_deny,
    },
    "cevita_permission_prompt": {
        "description": "Try to show a local Cevita approve/deny prompt, with CLI/MCP fallback when GUI is unavailable.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "request_id": _string("Pending permission request ID."),
                "password": _string("Optional Cevita owner password for L2/L3/L4 requests.", ""),
                "minutes": _integer("Minutes the resulting grant remains active.", 60, minimum=1),
                "no_gui": _bool("Skip GUI and return fallback instructions.", False),
            },
            required=["request_id"],
        ),
        "handler": tool_permission_prompt,
    },
    "cevita_normalize_text": {
        "description": "Normalize likely Chairman speech-to-text aliases only when the text is in Cevita context.",
        "inputSchema": _json_schema(
            {
                "text": _string("Text to normalize."),
                "force_cevita_context": _bool("Force Cevita-context normalization even if no context term is detected.", False),
            },
            required=["text"],
        ),
        "handler": tool_normalize_text,
    },
    "cevita_learn_correction": {
        "description": "Convert a Chairman correction into durable correction memory, a lesson, a graph edge, and an audit entry.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Project key.", "global"),
                "problem": _string("What went wrong."),
                "chairman_correction": _string("Chairman's correction."),
                "new_rule": _string("Rule to apply next time."),
                "source": _string("Source label.", "mcp-chairman-correction"),
            },
            required=["problem", "chairman_correction", "new_rule"],
        ),
        "handler": tool_learn_correction,
    },
    "cevita_export_neuron_graph": {
        "description": "Export recent cevita memory as a neuron graph for visualization or downstream AI agents.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Optional project key."),
                "limit": _integer("Maximum memories to export.", 40, minimum=1),
                "output_path": _string("Optional JSON output path to write."),
                "visualizer_graph_path": _string("Backward-compatible alias for output_path."),
            }
        ),
        "handler": tool_export_neuron_graph,
    },
    "cevita_memory_tree_export": {
        "description": "Export Cevita's local resident memory tree with a central self-learning growth trunk, safety roots, project trunks, task branches and memory leaves. Metadata only; no private content capture.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional Cevita home folder override."),
                "limit": _integer("Maximum memory records to organize into the tree.", 240, minimum=1),
                "output_path": _string("Optional JSON output path. Defaults to runtime index/memory_tree.json."),
            }
        ),
        "handler": tool_memory_tree_export,
    },
    "cevita_privacy_status": {
        "description": "Show Cevita Resident privacy policy, default-deny categories and local-only export boundary.",
        "inputSchema": _json_schema({"home": _string("Optional Cevita home folder override.")}),
        "handler": tool_privacy_status,
    },
    "cevita_resident_tick": {
        "description": "Run one privacy-safe Cevita Resident metadata tick and update the local memory tree.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional Cevita home folder override."),
                "roots": _string_array("Explicit project roots to inspect by metadata only."),
                "write_memory": _bool("Write a local resident tick memory.", True),
                "export_tree": _bool("Export/update the local memory tree JSON.", True),
            }
        ),
        "handler": tool_resident_tick,
    },
    "cevita_resident_status": {
        "description": "Show Cevita Resident state, privacy mode and memory tree location.",
        "inputSchema": _json_schema({"home": _string("Optional Cevita home folder override.")}),
        "handler": tool_resident_status,
    },
    "cevita_self_check": {
        "description": "Run Cevita self-diagnostics for memory, MCP tools, self-evolution loop, permissions, plugin config and visualizer files.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project_root": _string("Optional project root containing plugins/cevita and cevita_visualizer."),
                "write_report": _bool("Write reports/self_check_latest.*.", True),
            }
        ),
        "handler": tool_self_check,
    },
    "cevita_delivery_protocol": {
        "description": "Audit Cevita's delivery evidence protocol: startup, permission, build, quality, visual, package, install, D-drive and cleanup evidence.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "task": _string("Current task or deliverable being checked.", ""),
                "project_root": _string("Optional project root for this delivery.", ""),
                "write_report": _bool("Write reports/delivery_protocol/delivery_protocol_latest.*.", True),
            }
        ),
        "handler": tool_delivery_protocol,
    },
    "cevita_self_evolution_status": {
        "description": "Audit Cevita self-evolution/self-purification loop, including corrections, promoted rules, quality evidence and learning-vault state.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "write_report": _bool("Write reports/self_evolution/self_evolution_latest.json.", True),
            }
        ),
        "handler": tool_self_evolution_status,
    },
    "cevita_mini_model_status": {
        "description": "Show Cevita's local token-free mini model state, learned rules, agent interfaces and truth boundary.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "refresh_if_missing": _bool("Build the mini model if it is missing.", True),
            }
        ),
        "handler": tool_mini_model_status,
    },
    "cevita_mini_model_update": {
        "description": "Update Cevita's local mini model from memory, corrections, quality gates, learning vault, problem loop and local compute evidence.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Project key.", "cevita"),
                "project_root": _string("Optional project root for local agent/config detection.", ""),
                "reason": _string("Reason for this update.", "mcp"),
                "write_report": _bool("Write reports/mini_model/mini_model_latest.json.", True),
                "write_memory": _bool("Add a local memory record for this update.", True),
            }
        ),
        "handler": tool_mini_model_update,
    },
    "cevita_task_self_check": {
        "description": "Check a task against Cevita mini-model rules before an agent starts work, including permission/quality recommendations.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "task": _string("Task description to classify and self-check."),
                "project": _string("Project key.", "global"),
                "limit": _integer("Maximum recommended rules to return.", 8, minimum=1),
            },
            required=["task"],
        ),
        "handler": tool_task_self_check,
    },
    "cevita_idle_evolution_cycle": {
        "description": "Run a bounded local idle evolution cycle: mini-model update, safe learning queue, memory tree export and dry-run cleanup audit.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Project key.", "cevita"),
                "project_root": _string("Optional project root for cleanup/config detection.", ""),
                "roots": _string_array("Project roots to inspect by metadata only."),
                "execute": _bool("Execute only safe approved local steps.", True),
                "force": _bool("Run even if a recent cycle already updated the model.", False),
                "learning_limit": _integer("Maximum approved learning queue items to process.", 2, minimum=0),
                "write_report": _bool("Write reports/mini_model/idle_evolution_latest.json.", True),
            }
        ),
        "handler": tool_idle_evolution_cycle,
    },
    "cevita_local_compute_status": {
        "description": "Show whether Cevita is using CPU-only resident learning or eligible optional idle GPU local learning.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "write_report": _bool("Write reports/local_compute/local_compute_latest.json.", True),
            }
        ),
        "handler": tool_local_compute_status,
    },
    "cevita_idle_gpu_consent": {
        "description": "Enable or disable owner consent for optional idle GPU local learning. This does not allow private-content capture or upload.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "allowed": _bool("Allow Cevita to use a local GPU backend only when the computer is idle.", False),
            }
        ),
        "handler": tool_idle_gpu_consent,
    },
    "cevita_problem_loop_status": {
        "description": "Audit Cevita's discover-remember-correct problem loop and return coverage percentages.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Project key.", "cevita"),
                "write_report": _bool("Write reports/problem_loop/problem_loop_latest.json.", True),
            }
        ),
        "handler": tool_problem_loop_status,
    },
    "cevita_problem_record": {
        "description": "Record a discovered problem into Cevita's durable problem loop ledger.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Project key.", "cevita"),
                "title": _string("Short problem title."),
                "detail": _string("Problem details."),
                "source": _string("Where the problem was found.", "manual"),
                "severity": _string("Severity label.", "medium"),
                "evidence": _string_array("Evidence paths, test names, screenshots or logs."),
                "expected_rule": _string("Future rule expected from this problem.", ""),
            },
            required=["title", "detail"],
        ),
        "handler": tool_problem_record,
    },
    "cevita_problem_promote": {
        "description": "Promote a recorded problem into correction memory, a lesson, a rule and optional gate.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Project key.", "cevita"),
                "problem_id": _string("Problem id from cevita_problem_record."),
                "chairman_correction": _string("Chairman's correction or approved fix."),
                "new_rule": _string("Rule to apply next time."),
                "gate": _string("Checker, script or test proving the rule.", ""),
            },
            required=["problem_id", "chairman_correction", "new_rule"],
        ),
        "handler": tool_problem_promote,
    },
    "cevita_problem_verify": {
        "description": "Verify whether a promoted problem has stopped recurring.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "problem_id": _string("Problem id from cevita_problem_record."),
                "passed": _bool("True when the recurrence check passed.", False),
                "method": _string("Verification method such as smoke test, rendered preview or package scan."),
                "evidence": _string_array("Evidence paths, test names or report files."),
                "notes": _string("Verification notes.", ""),
            },
            required=["problem_id", "method"],
        ),
        "handler": tool_problem_verify,
    },
    "cevita_life_status": {
        "description": "Audit Cevita Life Kernel: identity continuity, health score, emotion-like state, survival pressure, learning debt and safety boundary.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "event": _string("Life-kernel event label.", "mcp-audit"),
                "outcome": _string("Outcome label such as ok, failed, blocked or needs-work.", "ok"),
                "task": _string("Current task context.", ""),
                "write_report": _bool("Write reports/life_kernel/life_kernel_latest.json.", True),
            }
        ),
        "handler": tool_life_status,
    },
    "cevita_life_tick": {
        "description": "Advance Cevita Life Kernel after a task, failure, correction or self-repair cycle and optionally write a memory.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "event": _string("Required event label, such as task-complete, correction, quality-failure or self-repair."),
                "outcome": _string("Outcome label such as ok, failed, blocked or needs-work.", "ok"),
                "task": _string("Current task context.", ""),
                "write_report": _bool("Write reports/life_kernel/life_kernel_latest.json.", True),
                "write_memory": _bool("Add a life-kernel tick memory.", True),
            },
            required=["event"],
        ),
        "handler": tool_life_tick,
    },
    "cevita_evolution_cycle": {
        "description": "Run one bounded Cevita self-evolution cycle: audit local evidence, write an evolution backlog, and optionally execute safe local learning steps.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Project key for this cycle.", "cevita"),
                "execute": _bool("Execute only safe local steps, such as processing approved learning queue items.", False),
                "learning_limit": _integer("Maximum learning queue items to process when execute is true.", 3, minimum=1),
                "write_report": _bool("Write reports/evolution_cycle/evolution_cycle_latest.json.", True),
            }
        ),
        "handler": tool_evolution_cycle,
    },
    "cevita_license_fingerprint": {
        "description": "Show the current computer's Cevita machine fingerprint for activation and anti-copy licensing.",
        "inputSchema": _json_schema({}),
        "handler": tool_license_fingerprint,
    },
    "cevita_license_status": {
        "description": "Show Cevita license status for this computer, including machine-bound validation result.",
        "inputSchema": _json_schema({"home": _string("Optional cevita home folder override.")}),
        "handler": tool_license_status,
    },
    "cevita_license_policy": {
        "description": "Show or write Cevita's persistent machine-bound license enforcement policy.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "write": _bool("Write permissions/license_policy.json.", False),
                "require_license": _bool("Persist hard-blocking license enforcement.", False),
                "edition": _string("Release edition: tester, commercial or owner-dev.", "tester"),
                "activation_customer": _string("Customer/tester name written to policy.", ""),
                "source": _string("Policy source, such as installer or mcp.", "mcp"),
                "reason": _string("Why this policy was written.", ""),
            }
        ),
        "handler": tool_license_policy,
    },
    "cevita_license_request": {
        "description": "Write a Cevita activation request for this computer so a machine-bound license can be issued.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "customer": _string("Customer or tester name.", ""),
                "plan": _string("Requested license plan.", "tester"),
                "write": _bool("Write permissions/activation_request.json.", True),
            }
        ),
        "handler": tool_license_request,
    },
    "cevita_license_enforce": {
        "description": "Enforce Cevita license policy and return blocked=true if a required machine-bound license is invalid.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "required": _bool("Require a valid machine-bound license. If omitted, use CEVITA_REQUIRE_LICENSE.", False),
            }
        ),
        "handler": tool_license_enforce,
    },
    "cevita_license_issuer_status": {
        "description": "Show Cevita issuer ledger, active seats and revoked licenses for commercial/tester activation management.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "customer": _string("Optional customer/tester filter."),
            }
        ),
        "handler": tool_license_issuer_status,
    },
    "cevita_license_revoke": {
        "description": "Revoke a Cevita license id in the local revocation list and issuer ledger.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "license_id": _string("License id to revoke."),
                "reason": _string("Revocation reason.", ""),
                "actor": _string("Revocation actor.", "issuer"),
            },
            required=["license_id"],
        ),
        "handler": tool_license_revoke,
    },
    "cevita_license_sync_revocations": {
        "description": "Download and install Cevita license revocation state from an activation server endpoint.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "url": _string("Revocation endpoint URL, for example http://127.0.0.1:8788/revocations."),
                "timeout": _number("Request timeout seconds.", 10),
            },
            required=["url"],
        ),
        "handler": tool_license_sync_revocations,
    },
    "cevita_license_order_create": {
        "description": "Create a Cevita commercial order with a seat limit for paid/tester activation management.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "customer": _string("Customer or tester name."),
                "order_id": _string("Optional external order id.", ""),
                "customer_id": _string("Optional Cevita customer id.", ""),
                "plan": _string("Plan name.", "commercial"),
                "seats": _integer("Number of allowed machines.", 1, minimum=1),
                "email": _string("Customer email.", ""),
                "amount_due": _number("Order amount due.", 0),
                "currency": _string("Order currency.", "USD"),
                "expires_at": _string("Optional ISO expiry timestamp.", ""),
                "features": _string_array("Feature codes included in this order."),
                "payment_ref": _string("Payment/order reference.", ""),
                "notes": _string("Internal notes.", ""),
                "status": _string("active, suspended or cancelled.", "active"),
                "activation_key": _string("Optional customer activation key; generated when omitted.", ""),
            },
            required=["customer"],
        ),
        "handler": tool_license_order_create,
    },
    "cevita_license_customer_upsert": {
        "description": "Create or update a Cevita commercial customer record.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "customer_id": _string("Optional Cevita customer id.", ""),
                "name": _string("Customer name.", ""),
                "email": _string("Customer email.", ""),
                "company": _string("Company name.", ""),
                "phone": _string("Phone number.", ""),
                "status": _string("active, suspended or blocked.", "active"),
                "notes": _string("Internal notes.", ""),
            }
        ),
        "handler": tool_license_customer_upsert,
    },
    "cevita_license_customer_status": {
        "description": "Show Cevita commercial customer records.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "customer_id": _string("Optional customer id.", ""),
                "email": _string("Optional email filter.", ""),
            }
        ),
        "handler": tool_license_customer_status,
    },
    "cevita_license_order_status": {
        "description": "Show Cevita commercial orders, seats and activated machines.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "order_id": _string("Optional order id filter.", ""),
                "customer": _string("Optional customer filter.", ""),
            }
        ),
        "handler": tool_license_order_status,
    },
    "cevita_license_payment_record": {
        "description": "Record a Cevita commercial payment against an order and update payment status.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "order_id": _string("Commercial order id."),
                "amount": _number("Payment amount.", 0),
                "currency": _string("Payment currency.", "USD"),
                "provider": _string("Payment provider or channel.", "manual"),
                "payment_ref": _string("Provider transaction/reference id.", ""),
                "status": _string("paid, pending, failed or refunded.", "paid"),
                "notes": _string("Internal notes.", ""),
                "received_at": _string("Optional ISO received timestamp.", ""),
            },
            required=["order_id", "amount"],
        ),
        "handler": tool_license_payment_record,
    },
    "cevita_license_order_renew": {
        "description": "Renew or update a Cevita commercial order's seats, expiry or status.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "order_id": _string("Order id to update."),
                "seats": _integer("Optional new seat count.", 1, minimum=1),
                "expires_at": _string("Optional ISO expiry timestamp.", ""),
                "status": _string("active, suspended or cancelled.", "active"),
                "notes": _string("Internal notes.", ""),
            },
            required=["order_id"],
        ),
        "handler": tool_license_order_renew,
    },
    "cevita_license_commercial_activate": {
        "description": "Issue a machine-bound license against a Cevita commercial order seat.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "order_id": _string("Commercial order id."),
                "activation_request": _string("Activation request JSON text or object."),
                "license_id": _string("Optional license id.", ""),
                "private_key": _string("Issuer private key file. Never ship this to testers.", ""),
                "out": _string("Optional output license JSON file.", ""),
                "expires_at": _string("Optional license expiry override.", ""),
                "features": _string_array("Optional feature override."),
            },
            required=["order_id", "activation_request"],
        ),
        "handler": tool_license_commercial_activate,
    },
    "cevita_license_online_activate": {
        "description": "Activate this computer online with a Cevita commercial order id and customer activation key.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "server_url": _string("Activation server base URL."),
                "order_id": _string("Commercial order id."),
                "activation_key": _string("Customer activation key for the order."),
                "customer": _string("Customer name written into the local activation request.", ""),
                "plan": _string("Requested plan.", "commercial"),
                "timeout": _number("Request timeout seconds.", 20),
            },
            required=["server_url", "order_id", "activation_key"],
        ),
        "handler": tool_license_online_activate,
    },
    "cevita_update_check": {
        "description": "Check a Cevita update manifest and report whether a newer package is available.",
        "inputSchema": _json_schema(
            {
                "manifest": _string("Manifest URL, JSON file path or JSON text."),
                "current_version": _string("Current installed Cevita version.", __version__),
                "timeout": _number("Request timeout seconds.", 10),
            },
            required=["manifest"],
        ),
        "handler": tool_update_check,
    },
    "cevita_update_download": {
        "description": "Download a newer Cevita update package and verify its size and sha256.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "manifest": _string("Manifest URL, JSON file path or JSON text."),
                "out_dir": _string("Optional download folder; defaults to D:/Temp/Cevita/updates when available.", ""),
                "current_version": _string("Current installed Cevita version.", __version__),
                "timeout": _number("Request timeout seconds.", 30),
            },
            required=["manifest"],
        ),
        "handler": tool_update_download,
    },
    "cevita_update_manifest": {
        "description": "Write a Cevita update manifest with package size and sha256 for release distribution.",
        "inputSchema": _json_schema(
            {
                "package": _string("Release package path."),
                "version": _string("Latest version advertised to clients."),
                "download_url": _string("Public or local URL clients will download."),
                "out": _string("Manifest JSON output path."),
                "mandatory": _bool("Whether this update is mandatory.", False),
                "min_supported_version": _string("Minimum version that may update directly.", ""),
                "release_notes": _string("Release notes shown by clients.", ""),
                "package_type": _string("Package type, usually zip or installer.", "zip"),
            },
            required=["package", "version", "download_url", "out"],
        ),
        "handler": tool_update_manifest,
    },
    "cevita_cleanup_audit": {
        "description": "Audit C-drive/generated cevita caches, test runtimes and build artifacts before cleanup or migration.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project_root": _string("Optional project root to scan."),
                "archive_root": _string("Optional archive root, preferably on D: or E:."),
                "min_age_days": _number("Minimum age in days for generated candidates.", 0),
                "include_system_temp": _bool("Also scan user Temp for age-gated tool temp files.", False),
                "include_heavy_dev": _bool("Also report heavy dev folders such as node_modules.", False),
                "include_c_drive_steward": _bool("Also audit full C-drive high-risk roots such as Downloads, browser caches and Codex caches.", True),
                "min_c_drive_free_gb": _number("Minimum acceptable C-drive free space in GB.", 20.0),
                "write_report": _bool("Write reports/cleanup_latest.*.", True),
            }
        ),
        "handler": tool_cleanup_audit,
    },
    "cevita_cleanup_run": {
        "description": "Dry-run or execute eligible cevita cleanup actions with audit logging and optional archive migration.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project_root": _string("Optional project root to scan."),
                "archive_root": _string("Optional archive root, preferably on D: or E:."),
                "min_age_days": _number("Minimum age in days for generated candidates.", 0),
                "include_system_temp": _bool("Also scan user Temp for age-gated tool temp files.", False),
                "include_heavy_dev": _bool("Also report heavy dev folders such as node_modules.", False),
                "include_c_drive_steward": _bool("Also audit full C-drive high-risk roots such as Downloads, browser caches and Codex caches.", True),
                "min_c_drive_free_gb": _number("Minimum acceptable C-drive free space in GB.", 20.0),
                "execute": _bool("Actually delete/move eligible candidates. Default false means dry-run.", False),
                "move_generated": _bool("Move generated-artifact candidates to archive root.", False),
            }
        ),
        "handler": tool_cleanup_run,
    },
    "cevita_learning_vault_audit": {
        "description": "Initialize and audit Cevita's local learning vault, including queue and source counts.",
        "inputSchema": _json_schema({"home": _string("Optional cevita home folder override.")}),
        "handler": tool_learning_vault_audit,
    },
    "cevita_benchmark_status": {
        "description": "Show Cevita's official competitor benchmark sources and whether the market-benchmarking neuron track is ready.",
        "inputSchema": _json_schema({"home": _string("Optional Cevita home folder override.")}),
        "handler": tool_benchmark_status,
    },
    "cevita_benchmark_sync": {
        "description": "Ingest official competitor lessons into Cevita's learning vault and queue a source-attributed evolution plan.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional Cevita home folder override."),
                "project": _string("Project key.", "cevita"),
                "task": _string("Optional evolution task prompt. If omitted, Cevita uses the built-in benchmark integration task.", ""),
            }
        ),
        "handler": tool_benchmark_sync,
    },
    "cevita_learning_plan": {
        "description": "Create and queue a Cevita learning plan for a task, mapping it to capability-neuron tracks.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Project key.", "global"),
                "task": _string("Task or capability gap to learn for."),
                "limit": _integer("Maximum learning tracks to queue.", 8, minimum=1),
            },
            required=["task"],
        ),
        "handler": tool_learning_plan,
    },
    "cevita_learning_process_queue": {
        "description": "Process queued Cevita learning tasks into local notes, durable memory and a knowledge index.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Optional project filter."),
                "limit": _integer("Maximum queued tasks to process.", 5, minimum=1),
                "dry_run": _bool("Preview selected tasks without writing notes or index files.", False),
            }
        ),
        "handler": tool_learning_process_queue,
    },
    "cevita_learning_ingest_text": {
        "description": "Ingest trusted text into Cevita's learning vault and add a source memory.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Project key.", "global"),
                "title": _string("Source title."),
                "text": _string("Source text."),
                "source": _string("Source attribution."),
                "tags": _string_array("Optional tags."),
            },
            required=["title", "text", "source"],
        ),
        "handler": tool_learning_ingest_text,
    },
    "cevita_learning_fetch_url": {
        "description": "Fetch a size-limited public URL into Cevita's learning vault with source attribution.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Project key.", "global"),
                "url": _string("HTTP or HTTPS URL."),
                "title": _string("Optional source title."),
                "tags": _string_array("Optional tags."),
                "max_bytes": _integer("Maximum bytes to fetch.", 2_000_000, minimum=1),
            },
            required=["url"],
        ),
        "handler": tool_learning_fetch_url,
    },
    "cevita_onboarding_consent": {
        "description": "Create an explicit Cevita onboarding consent request before reading local user history or work-context files.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "purpose": _string("Why Cevita needs local onboarding context.", "Build a local user habit and work-context profile for Cevita."),
                "scopes": _string_array("Consent scopes, usually history_import."),
                "expires_hours": _integer("How long the confirmation token is valid.", 24, minimum=1),
                "max_files": _integer("Maximum files allowed by the consent request.", 200, minimum=1),
                "max_total_bytes": _integer("Maximum total imported bytes allowed by the consent request.", 5_000_000, minimum=1),
            }
        ),
        "handler": tool_onboarding_consent,
    },
    "cevita_onboarding_import": {
        "description": "Import explicit local text roots into a Cevita user habit profile after the owner supplies the consent token.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "roots": _string_array("Explicit files or folders to scan. Cevita never scans the whole computer by default."),
                "consent_token": _string("Confirmation token returned by cevita_onboarding_consent. Required unless dry_run is true."),
                "project": _string("Project key for the imported profile.", "user-profile"),
                "max_files": _integer("Maximum files to consider.", 200, minimum=1),
                "max_bytes_per_file": _integer("Maximum bytes read per file.", 120_000, minimum=1),
                "max_total_bytes": _integer("Maximum total bytes read.", 5_000_000, minimum=1),
                "dry_run": _bool("Preview candidate files without reading content or writing memory.", False),
            },
            required=["roots"],
        ),
        "handler": tool_onboarding_import,
    },
    "cevita_asset_scan": {
        "description": "Scan and update Cevita's local software asset memory, including CAD/FreeCAD, office tools, browsers and runtimes.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "write_memory": _bool("Add a summary fact memory for this scan.", True),
            }
        ),
        "handler": tool_asset_scan,
    },
    "cevita_asset_search": {
        "description": "Search Cevita's local software asset memory before rediscovering tools from scratch.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "query": _string("Search text such as CAD, FreeCAD, WPS, Chrome or Python.", ""),
                "category": _string("Optional category such as cad, office, browser, runtime."),
                "limit": _integer("Maximum results.", 10, minimum=1),
            }
        ),
        "handler": tool_asset_search,
    },
    "cevita_asset_add": {
        "description": "Manually register a local software asset, executable path, aliases and notes into Cevita memory.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "name": _string("Asset name."),
                "category": _string("Asset category.", "tool"),
                "path": _string("Executable path, if known.", ""),
                "aliases": _string_array("Aliases such as CAD, WPS or browser."),
                "tags": _string_array("Tags for retrieval."),
                "version": _string("Optional version string.", ""),
                "notes": _string("Optional notes.", ""),
                "source": _string("Source label.", "mcp"),
            },
            required=["name"],
        ),
        "handler": tool_asset_add,
    },
    "cevita_quality_gate": {
        "description": "Audit deliverable files before handoff and write local quality-gate evidence.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "project": _string("Project key.", "global"),
                "paths": _string_array("Files to audit."),
                "required_terms": _string_array("Terms that must appear in visible text."),
                "strict": _bool("Fail hard and return blocked=True when required checks fail."),
                "write_report": _bool("Write reports/quality_gates/quality_gate_latest.json.", True),
            },
            required=["paths"],
        ),
        "handler": tool_quality_gate,
    },
    "cevita_system_diagnostics": {
        "description": "Audit scheduled tasks and startup entries that may cause short command-window popups; does not change settings.",
        "inputSchema": _json_schema(
            {
                "home": _string("Optional cevita home folder override."),
                "write_report": _bool("Write reports/system_diagnostics/system_noise_latest.json.", True),
            }
        ),
        "handler": tool_system_diagnostics,
    },
}


def _public_tool_name(name: str) -> str:
    return name.replace("cevita_", "cevita_", 1) if name.startswith("cevita_") else name


def _public_text(value: str) -> str:
    return (
        value.replace("Cevita", "Cevita")
        .replace("cevita", "Cevita")
        .replace("plugins/Cevita", "Cevita plugin")
        .replace("plugins\\Cevita", "Cevita plugin")
    )


def _public_schema(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _public_schema(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_public_schema(item) for item in value]
    if isinstance(value, str):
        return _public_text(value)
    return value


TOOLS: dict[str, dict[str, Any]] = {
    _public_tool_name(name): {
        **spec,
        "description": _public_text(str(spec["description"])),
        "inputSchema": _public_schema(spec["inputSchema"]),
    }
    for name, spec in _TOOL_SPECS.items()
}


def _tool_aliases() -> dict[str, str]:
    aliases = {legacy: _public_tool_name(legacy) for legacy in _TOOL_SPECS}
    mapping = {
        "init": "health",
        "context.get_startup_pack": "get_startup_context",
        "memory.search": "search_memory",
        "memory.add": "add_memory",
        "permissions.preflight": "permission_preflight",
        "permission.request": "permission_request",
        "permission.request_status": "permission_request_status",
        "permission.approve": "permission_approve",
        "permission.deny": "permission_deny",
        "permission.prompt": "permission_prompt",
        "text.normalize": "normalize_text",
        "learn_correction": "learn_correction",
        "learning_vault.audit": "learning_vault_audit",
        "benchmark.status": "benchmark_status",
        "benchmark.sync": "benchmark_sync",
        "learning.plan": "learning_plan",
        "learning.process_queue": "learning_process_queue",
        "onboarding.consent": "onboarding_consent",
        "onboarding.import": "onboarding_import",
        "assets.scan": "asset_scan",
        "assets.search": "asset_search",
        "assets.add": "asset_add",
        "quality_gate": "quality_gate",
        "system.diagnostics": "system_diagnostics",
        "self_evolution.status": "self_evolution_status",
        "evolution.cycle": "evolution_cycle",
        "mini_model.status": "mini_model_status",
        "mini_model.update": "mini_model_update",
        "task.self_check": "task_self_check",
        "idle_evolution.cycle": "idle_evolution_cycle",
        "local_compute.status": "local_compute_status",
        "local_compute.idle_gpu_consent": "idle_gpu_consent",
        "problem_loop.status": "problem_loop_status",
        "problem.record": "problem_record",
        "problem.promote": "problem_promote",
        "problem.verify": "problem_verify",
        "life.status": "life_status",
        "life.tick": "life_tick",
        "memory_tree.export": "memory_tree_export",
        "privacy.status": "privacy_status",
        "resident.tick": "resident_tick",
        "resident.status": "resident_status",
        "license.fingerprint": "license_fingerprint",
        "license.status": "license_status",
        "license.policy": "license_policy",
        "license.request": "license_request",
        "license.enforce": "license_enforce",
        "license.issuer_status": "license_issuer_status",
        "license.revoke": "license_revoke",
        "license.sync_revocations": "license_sync_revocations",
        "license.customer_upsert": "license_customer_upsert",
        "license.customer_status": "license_customer_status",
        "license.order_create": "license_order_create",
        "license.order_status": "license_order_status",
        "license.payment_record": "license_payment_record",
        "license.order_renew": "license_order_renew",
        "license.commercial_activate": "license_commercial_activate",
    }
    for dotted, suffix in mapping.items():
        aliases[f"cevita.{dotted}"] = f"cevita_{suffix}"
    return aliases


ALIASES: dict[str, str] = _tool_aliases()


def _tool_descriptions() -> list[dict[str, Any]]:
    tools = []
    for name, spec in TOOLS.items():
        tools.append(
            {
                "name": name,
                "description": spec["description"],
                "inputSchema": spec["inputSchema"],
            }
        )
    return tools


PROMPTS: dict[str, dict[str, Any]] = {
    "cevita_startup": {
        "description": "Load Cevita's startup context before a substantial task.",
        "arguments": [
            {"name": "project", "description": "Optional project key, such as cevita.", "required": False},
            {"name": "task", "description": "Current user task or request.", "required": False},
            {"name": "cwd", "description": "Current working directory for project detection.", "required": False},
            {"name": "recent_limit", "description": "Number of recent memories to include.", "required": False},
            {"name": "home", "description": "Optional Cevita home folder override.", "required": False},
        ],
    }
}


PROMPT_ALIASES = {"cevita_startup": "cevita_startup"}


def _prompt_descriptions() -> list[dict[str, Any]]:
    return [
        {
            "name": name,
            "description": spec["description"],
            "arguments": spec["arguments"],
        }
        for name, spec in PROMPTS.items()
    ]


def _handle_prompt_get(params: dict[str, Any]) -> dict[str, Any]:
    name = PROMPT_ALIASES.get(str(params.get("name", "")), str(params.get("name", "")))
    if name not in PROMPTS:
        raise ValueError(f"unknown prompt: {name}")
    arguments = params.get("arguments") or {}
    if not isinstance(arguments, dict):
        raise ValueError("prompts/get params.arguments must be an object")

    paths = _paths(arguments)
    store = CevitaStore(paths)
    store.init()
    pack = build_startup_pack(
        paths,
        project=arguments.get("project"),
        task_text=str(arguments.get("task", "")),
        cwd=arguments.get("cwd"),
        recent_limit=int(arguments.get("recent_limit", 8)),
    )
    store.write_audit(
        event="mcp.prompt.startup",
        action="memory.search",
        target=str(paths.home),
        risk_level="L0",
        result="ok",
        reason="startup context requested through MCP prompt",
        evidence=[name],
    )
    return {
        "description": PROMPTS[name]["description"],
        "messages": [
            {
                "role": "user",
                "content": {
                    "type": "text",
                    "text": (
                        "Use this Cevita startup context before acting. "
                        "Address the user as 主席. Use only Cevita / 能力进化体 as the product identity. "
                        "run permission preflight before risky actions, and capture corrections as memory.\n\n"
                        f"{pack}"
                    ),
                },
            }
        ],
    }


def _as_tool_result(payload: dict[str, Any], is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(payload, ensure_ascii=False, indent=2),
            }
        ],
        "structuredContent": payload,
        "isError": is_error,
    }


LICENSE_GATE_EXEMPT_TOOLS = {
    "cevita_health",
    "cevita_license_fingerprint",
    "cevita_license_status",
    "cevita_license_policy",
    "cevita_license_request",
    "cevita_license_enforce",
    "cevita_license_online_activate",
    "cevita_license_sync_revocations",
}


def _handle_tool_call(params: dict[str, Any]) -> dict[str, Any]:
    raw_name = str(params.get("name", ""))
    name = ALIASES.get(raw_name, raw_name)
    arguments = params.get("arguments") or {}
    if not isinstance(arguments, dict):
        raise ValueError("tools/call params.arguments must be an object")
    spec = TOOLS.get(name)
    if not spec:
        raise ValueError(f"unknown tool: {raw_name}")
    if name not in LICENSE_GATE_EXEMPT_TOOLS:
        gate = enforce_license(_paths(arguments))
        if gate.get("blocked"):
            return _as_tool_result({**gate, "tool": name, "global_license_gate": True}, is_error=True)
    handler: Callable[[dict[str, Any]], dict[str, Any]] = spec["handler"]
    return _as_tool_result(handler(arguments))


def _handle_request(request: dict[str, Any]) -> dict[str, Any] | None:
    request_id = request.get("id")
    method = request.get("method")
    params = request.get("params") or {}

    if method in {"notifications/initialized", "notifications/cancelled"}:
        return None
    if method == "ping":
        return {}
    if method == "logging/setLevel":
        return {}
    if method == "initialize":
        client_protocol = ""
        if isinstance(params, dict):
            client_protocol = str(params.get("protocolVersion", ""))
        return {
            "protocolVersion": client_protocol or PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}, "prompts": {"listChanged": False}},
            "serverInfo": {"name": "cevita", "version": __version__},
        }
    if method == "tools/list":
        return {"tools": _tool_descriptions()}
    if method == "resources/list":
        return {"resources": []}
    if method == "prompts/list":
        return {"prompts": _prompt_descriptions()}
    if method == "prompts/get":
        if not isinstance(params, dict):
            raise ValueError("prompts/get params must be an object")
        return _handle_prompt_get(params)
    if method == "tools/call":
        if not isinstance(params, dict):
            raise ValueError("tools/call params must be an object")
        return _handle_tool_call(params)

    if request_id is None:
        return None
    raise ValueError(f"unsupported method: {method}")


def _write_response(request_id: Any, result: dict[str, Any] | None = None, error: dict[str, Any] | None = None) -> None:
    response: dict[str, Any] = {"jsonrpc": "2.0", "id": request_id}
    if error is not None:
        response["error"] = error
    else:
        response["result"] = result if result is not None else {}
    print(json.dumps(response, ensure_ascii=False), flush=True)


def main() -> None:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        request_id: Any = None
        try:
            request = json.loads(line)
            request_id = request.get("id")
            result = _handle_request(request)
            if request_id is not None:
                _write_response(request_id, result=result)
        except Exception as exc:
            if os.environ.get("CEVITA_MCP_DEBUG") == "1":
                traceback.print_exc(file=sys.stderr)
            if request_id is not None:
                _write_response(
                    request_id,
                    error={
                        "code": -32000,
                        "message": str(exc),
                    },
                )


if __name__ == "__main__":
    main()


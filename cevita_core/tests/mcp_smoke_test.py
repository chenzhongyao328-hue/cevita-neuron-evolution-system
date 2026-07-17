from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def rpc(proc: subprocess.Popen[str], method: str, params: dict | None = None, request_id: int = 1) -> dict:
    assert proc.stdin is not None
    assert proc.stdout is not None
    payload = {"jsonrpc": "2.0", "id": request_id, "method": method}
    if params is not None:
        payload["params"] = params
    proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
    proc.stdin.flush()
    line = proc.stdout.readline()
    if not line:
        stderr = proc.stderr.read() if proc.stderr else ""
        raise AssertionError(f"missing response for {method}; stderr={stderr}")
    response = json.loads(line)
    if "error" in response:
        raise AssertionError(response["error"])
    return response["result"]


def notification(proc: subprocess.Popen[str], method: str, params: dict | None = None) -> None:
    assert proc.stdin is not None
    payload = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        payload["params"] = params
    proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
    proc.stdin.flush()


def tool_call(proc: subprocess.Popen[str], name: str, arguments: dict, request_id: int) -> dict:
    result = rpc(proc, "tools/call", {"name": name, "arguments": arguments}, request_id=request_id)
    assert result["isError"] is False
    return result["structuredContent"]


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    project_root = Path(os.environ.get("CEVITA_PROJECT_ROOT", str(repo))).resolve()
    module_root = repo / "cevita_core" if (repo / "cevita_core").exists() else Path(__file__).resolve().parents[1]
    home = repo / "cevita_runtime_mcp_test"
    if home.exists():
        import shutil

        shutil.rmtree(home)

    env = os.environ.copy()
    env["CEVITA_HOME"] = str(home)
    env["PYTHONPATH"] = str(module_root)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.Popen(
        [sys.executable, "-m", "cevita.mcp_server"],
        cwd=str(project_root),
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    try:
        init = rpc(
            proc,
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "cevita-mcp-smoke", "version": "0"},
            },
            request_id=1,
        )
        assert init["serverInfo"]["name"] == "cevita"
        assert "prompts" in init["capabilities"]
        notification(proc, "notifications/initialized")

        listed = rpc(proc, "tools/list", request_id=2)
        tool_names = {tool["name"] for tool in listed["tools"]}
        required = {
            "cevita_health",
            "cevita_get_startup_context",
            "cevita_search_memory",
            "cevita_add_memory",
            "cevita_permission_preflight",
            "cevita_permission_request",
            "cevita_permission_request_status",
            "cevita_permission_approve",
            "cevita_permission_deny",
            "cevita_permission_prompt",
            "cevita_normalize_text",
            "cevita_learn_correction",
            "cevita_export_neuron_graph",
            "cevita_memory_tree_export",
            "cevita_privacy_status",
            "cevita_resident_tick",
            "cevita_resident_status",
            "cevita_self_check",
            "cevita_self_evolution_status",
            "cevita_cleanup_audit",
            "cevita_cleanup_run",
            "cevita_learning_vault_audit",
            "cevita_benchmark_status",
            "cevita_benchmark_sync",
            "cevita_learning_plan",
            "cevita_learning_process_queue",
            "cevita_learning_ingest_text",
            "cevita_learning_fetch_url",
            "cevita_onboarding_consent",
            "cevita_onboarding_import",
            "cevita_asset_scan",
            "cevita_asset_search",
            "cevita_asset_add",
            "cevita_quality_gate",
            "cevita_system_diagnostics",
            "cevita_life_status",
            "cevita_life_tick",
            "cevita_evolution_cycle",
            "cevita_problem_loop_status",
            "cevita_problem_record",
            "cevita_problem_promote",
            "cevita_problem_verify",
            "cevita_license_fingerprint",
            "cevita_license_status",
            "cevita_license_policy",
            "cevita_license_request",
            "cevita_license_enforce",
            "cevita_license_issuer_status",
            "cevita_license_revoke",
            "cevita_license_sync_revocations",
            "cevita_license_order_create",
            "cevita_license_order_status",
            "cevita_license_order_renew",
            "cevita_license_customer_upsert",
            "cevita_license_customer_status",
            "cevita_license_payment_record",
            "cevita_license_commercial_activate",
            "cevita_license_online_activate",
            "cevita_update_check",
            "cevita_update_download",
            "cevita_update_manifest",
        }
        assert required <= tool_names

        prompts = rpc(proc, "prompts/list", request_id=12)
        prompt_names = {prompt["name"] for prompt in prompts["prompts"]}
        assert "cevita_startup" in prompt_names
        startup_prompt = rpc(
            proc,
            "prompts/get",
            {
                "name": "cevita_startup",
                "arguments": {"project": "cevita", "task": "MCP prompt startup", "cwd": str(project_root)},
            },
            request_id=13,
        )
        prompt_text = startup_prompt["messages"][0]["content"]["text"]
        assert "Cevita Startup Context" in prompt_text
        assert "主席" in prompt_text

        health = tool_call(proc, "cevita_health", {}, request_id=3)
        assert health["ok"] is True
        assert health["home"] == str(home)

        added = tool_call(
            proc,
            "cevita_add_memory",
            {
                "type": "decision",
                "project": "cevita",
                "text": "MCP smoke test memory: Codex can call Cevita tools.",
                "source": "mcp-smoke-test",
            },
            request_id=4,
        )
        assert added["memory_id"].startswith("mem-")

        searched = tool_call(
            proc,
            "cevita_search_memory",
            {"query": "Codex", "project": "cevita", "limit": 5},
            request_id=5,
        )
        assert searched["results"], searched

        startup = tool_call(
            proc,
            "cevita_get_startup_context",
            {"project": "cevita", "task": "MCP smoke startup", "cwd": str(project_root), "write_report": True},
            request_id=6,
        )
        assert "Cevita Startup Context" in startup["startup_context"]
        assert "## Learning Vault" in startup["startup_context"]
        assert startup["report_path"]

        vault = tool_call(proc, "cevita_learning_vault_audit", {}, request_id=14)
        assert vault["ok"] is True
        assert "learning_vault" in vault["vault"]

        benchmark_status = tool_call(proc, "cevita_benchmark_status", {}, request_id=26)
        assert benchmark_status["ok"] is True
        assert benchmark_status["track_present"] is True
        assert benchmark_status["official_source_count"] >= 8

        benchmark_sync = tool_call(
            proc,
            "cevita_benchmark_sync",
            {
                "project": "cevita",
                "task": "MCP smoke-test Cevita official competitor benchmarking and benchmark lesson sync",
            },
            request_id=27,
        )
        assert benchmark_sync["ok"] is True
        assert benchmark_sync["benchmark_source"]["source_id"].startswith("src-")
        assert benchmark_sync["learning_plan"]["tasks"], benchmark_sync

        plan = tool_call(
            proc,
            "cevita_learning_plan",
            {
                "project": "cevita",
                "task": "Improve self-evolution, self-purification, software asset memory and quality gates",
                "limit": 4,
            },
            request_id=15,
        )
        assert plan["tasks"], plan

        queue_preview = tool_call(
            proc,
            "cevita_learning_process_queue",
            {"project": "cevita", "limit": 1, "dry_run": True},
            request_id=28,
        )
        assert queue_preview["ok"] is True
        assert queue_preview["selected_count"] >= 1

        evolution_cycle = tool_call(
            proc,
            "cevita_evolution_cycle",
            {"project": "cevita", "learning_limit": 1, "execute": False},
            request_id=39,
        )
        assert evolution_cycle["ok"] is True
        assert evolution_cycle["mode"] == "planned_only"
        assert "evolution_backlog.jsonl" in evolution_cycle["backlog_file"]

        problem_record = tool_call(
            proc,
            "cevita_problem_record",
            {
                "project": "cevita",
                "title": "MCP problem loop must not stop at temporary chat memory",
                "detail": "Cevita needs a durable problem ledger, promoted rule and recurrence verification evidence.",
                "source": "mcp-smoke-test",
                "severity": "high",
                "evidence": ["mcp_tool_list", "problem_loop_ledger"],
                "expected_rule": "Recorded problems must be promoted and verified before claiming fixed behavior.",
            },
            request_id=41,
        )
        assert problem_record["ok"] is True
        problem_id = problem_record["problem"]["problem_id"]
        problem_promote = tool_call(
            proc,
            "cevita_problem_promote",
            {
                "project": "cevita",
                "problem_id": problem_id,
                "chairman_correction": "Problem memory has to become a reusable rule and gate, not only a chat reply.",
                "new_rule": "Every repeated Cevita failure must become problem-loop memory, a promoted rule and a verification record.",
                "gate": "mcp-smoke-problem-loop",
            },
            request_id=42,
        )
        assert problem_promote["ok"] is True
        problem_verify = tool_call(
            proc,
            "cevita_problem_verify",
            {
                "problem_id": problem_id,
                "passed": True,
                "method": "MCP smoke problem-loop verification",
                "evidence": ["cevita_problem_loop_status", "mcp_smoke_test.py"],
                "notes": "MCP tools can record, promote and verify problems.",
            },
            request_id=43,
        )
        assert problem_verify["ok"] is True
        problem_status = tool_call(
            proc,
            "cevita_problem_loop_status",
            {"project": "cevita"},
            request_id=44,
        )
        assert problem_status["ok"] is True
        assert problem_status["problem_counts"]["verified"] >= 1

        ingested = tool_call(
            proc,
            "cevita_learning_ingest_text",
            {
                "project": "cevita",
                "title": "MCP learning vault note",
                "text": "MCP tools must be able to put trusted text into Cevita's local learning vault.",
                "source": "mcp-smoke-test",
                "tags": ["learning-vault", "mcp"],
            },
            request_id=16,
        )
        assert ingested["source_id"].startswith("src-")

        onboarding_dir = home / "onboarding_samples"
        onboarding_dir.mkdir(parents=True, exist_ok=True)
        (onboarding_dir / "mcp_work_habits.md").write_text(
            "Cevita must remember owner preferences and run quality gates before delivery.\n"
            "以后文件必须自检，PPT/Word/WPS 不能乱排版。\n",
            encoding="utf-8",
        )
        (onboarding_dir / "private_token.txt").write_text("should be skipped\n", encoding="utf-8")
        onboarding_preview = tool_call(
            proc,
            "cevita_onboarding_import",
            {"roots": [str(onboarding_dir)], "project": "cevita", "dry_run": True},
            request_id=29,
        )
        assert onboarding_preview["ok"] is True
        assert onboarding_preview["content_read"] is False
        assert onboarding_preview["candidate_count"] == 1
        onboarding_consent = tool_call(
            proc,
            "cevita_onboarding_consent",
            {"purpose": "MCP smoke-test owner approved onboarding import", "max_files": 10},
            request_id=30,
        )
        assert onboarding_consent["confirmation_token"].startswith("CEVITA-ONBOARD-")
        onboarding_import = tool_call(
            proc,
            "cevita_onboarding_import",
            {
                "roots": [str(onboarding_dir)],
                "project": "cevita",
                "consent_token": onboarding_consent["confirmation_token"],
            },
            request_id=38,
        )
        assert onboarding_import["ok"] is True
        assert onboarding_import["profile"]["imported_count"] == 1

        asset_added = tool_call(
            proc,
            "cevita_asset_add",
            {
                "name": "FreeCAD",
                "category": "cad",
                "path": str(project_root / "fake-FreeCAD.exe"),
                "aliases": ["CAD", "3D"],
                "tags": ["cad", "design"],
                "notes": "MCP smoke registered CAD asset",
                "source": "mcp-smoke-test",
            },
            request_id=17,
        )
        assert asset_added["asset"]["name"] == "FreeCAD"

        asset_search = tool_call(
            proc,
            "cevita_asset_search",
            {"query": "CAD", "limit": 5},
            request_id=18,
        )
        assert asset_search["results"], asset_search

        asset_scan = tool_call(
            proc,
            "cevita_asset_scan",
            {"write_memory": False},
            request_id=19,
        )
        assert asset_scan["ok"] is True
        assert "software_assets.json" in asset_scan["registry"]

        normalized = tool_call(
            proc,
            "cevita_normalize_text",
            {"text": "Cevita 能力计划题 需要升级"},
            request_id=20,
        )
        assert normalized["changed"] is True
        assert "能力进化体" in normalized["normalized"]

        quality_probe = home / "mcp_quality_probe.txt"
        quality_probe.write_text("Cevita / 能力进化体 MCP quality gate probe.\n", encoding="utf-8")
        quality_gate = tool_call(
            proc,
            "cevita_quality_gate",
            {
                "project": "cevita",
                "paths": [str(quality_probe)],
                "required_terms": ["Cevita", "能力进化体"],
                "write_report": True,
            },
            request_id=21,
        )
        assert quality_gate["ok"] is True

        system_diag = tool_call(
            proc,
            "cevita_system_diagnostics",
            {"write_report": False},
            request_id=22,
        )
        assert system_diag["ok"] is True
        assert "scheduled_task_count" in system_diag

        preflight = tool_call(
            proc,
            "cevita_permission_preflight",
            {"actions": ["file.write"], "paths": [str(home / "reports" / "mcp.txt")]},
            request_id=23,
        )
        assert preflight["preflight"]["risk_level"] == "L1"

        permission_request = tool_call(
            proc,
            "cevita_permission_request",
            {
                "actions": ["file.write"],
                "paths": [str(home / "reports" / "mcp_permission_probe.txt")],
                "purpose": "MCP smoke-test user decision loop",
            },
            request_id=46,
        )
        assert permission_request["ok"] is True
        mcp_request_id = permission_request["request"]["request_id"]
        permission_status = tool_call(
            proc,
            "cevita_permission_request_status",
            {"request_id": mcp_request_id},
            request_id=47,
        )
        assert permission_status["request"]["status"] == "pending"
        permission_approved = tool_call(
            proc,
            "cevita_permission_approve",
            {"request_id": mcp_request_id, "minutes": 30, "note": "mcp smoke approval"},
            request_id=48,
        )
        assert permission_approved["ok"] is True
        assert permission_approved["request"]["status"] == "approved"
        assert permission_approved["grants"], permission_approved

        permission_prompt_request = tool_call(
            proc,
            "cevita_permission_request",
            {
                "actions": ["file.write"],
                "paths": [str(home / "reports" / "mcp_prompt_probe.txt")],
                "purpose": "MCP smoke-test no-GUI prompt fallback",
            },
            request_id=49,
        )
        permission_prompt = tool_call(
            proc,
            "cevita_permission_prompt",
            {"request_id": permission_prompt_request["request"]["request_id"], "no_gui": True},
            request_id=50,
        )
        assert permission_prompt["ok"] is True
        assert permission_prompt["mode"] == "no_gui"

        permission_denied_request = tool_call(
            proc,
            "cevita_permission_request",
            {
                "actions": ["file.write"],
                "paths": [str(home / "reports" / "mcp_denied_probe.txt")],
                "purpose": "MCP smoke-test denial branch",
            },
            request_id=51,
        )
        permission_denied = tool_call(
            proc,
            "cevita_permission_deny",
            {"request_id": permission_denied_request["request"]["request_id"], "reason": "mcp smoke denial"},
            request_id=52,
        )
        assert permission_denied["ok"] is True
        assert permission_denied["request"]["status"] == "denied"

        learned = tool_call(
            proc,
            "cevita_learn_correction",
            {
                "project": "cevita",
                "problem": "MCP placeholder returned not implemented.",
                "chairman_correction": "MCP server must execute tools.",
                "new_rule": "MCP tools must run real Cevita functions and be smoke-tested.",
            },
            request_id=8,
        )
        assert learned["correction_id"].startswith("mem-")

        graph = tool_call(proc, "cevita_export_neuron_graph", {"project": "cevita", "limit": 10}, request_id=9)
        assert len(graph["graph"]["nodes"]) >= 2
        assert any(node["id"] == "learning-vault" for node in graph["graph"]["nodes"])

        privacy = tool_call(proc, "cevita_privacy_status", {}, request_id=53)
        assert privacy["local_only"] is True
        assert privacy["default_capture"]["file_content"] is False
        resident_tick = tool_call(
            proc,
            "cevita_resident_tick",
            {"roots": [str(project_root)], "write_memory": True, "export_tree": True},
            request_id=54,
        )
        assert resident_tick["ok"] is True
        assert resident_tick["metadata"]["content_read"] is False
        memory_tree = tool_call(proc, "cevita_memory_tree_export", {"limit": 80}, request_id=55)
        assert memory_tree["soil"]["network_upload"] is False
        assert memory_tree["counts"]["roots"] >= 8
        assert memory_tree["growth"]["center"] is True
        growth_labels = {level["label"] for level in memory_tree["growth"]["levels"]}
        assert "Doctor-level / 博士级" in growth_labels
        assert "Industry Leader / 行业领先者" in growth_labels
        assert len(memory_tree["growth"]["growth_loops"]) >= 5
        resident_status = tool_call(proc, "cevita_resident_status", {}, request_id=56)
        assert resident_status["state"]["ticks"] >= 1

        self_check = tool_call(
            proc,
            "cevita_self_check",
            {"project_root": str(project_root), "write_report": True},
            request_id=10,
        )
        assert self_check["ok"] is True

        self_evolution = tool_call(
            proc,
            "cevita_self_evolution_status",
            {"write_report": True},
            request_id=16,
        )
        assert self_evolution["score"] >= 50

        life_status = tool_call(
            proc,
            "cevita_life_status",
            {"event": "mcp-smoke-test", "task": "Cevita Life Kernel MCP smoke test", "write_report": True},
            request_id=24,
        )
        assert life_status["ok"] is True
        assert life_status["health"]["score"] >= 50
        assert "emotion_state" in life_status

        life_tick = tool_call(
            proc,
            "cevita_life_tick",
            {
                "event": "mcp-smoke-task-complete",
                "outcome": "ok",
                "task": "Cevita Life Kernel MCP tick smoke test",
                "write_report": True,
                "write_memory": True,
            },
            request_id=25,
        )
        assert life_tick["ok"] is True
        assert life_tick["memory_id"].startswith("mem-")

        license_fp = tool_call(proc, "cevita_license_fingerprint", {}, request_id=31)
        assert license_fp["machine_fingerprint"]["fingerprint"]
        license_status = tool_call(proc, "cevita_license_status", {}, request_id=32)
        assert "machine_fingerprint" in license_status
        assert license_status["valid"] is False
        license_policy = tool_call(
            proc,
            "cevita_license_policy",
            {
                "write": True,
                "require_license": True,
                "edition": "commercial",
                "activation_customer": "MCP Smoke Tester",
                "source": "mcp-smoke-test",
            },
            request_id=38,
        )
        assert license_policy["ok"] is True
        assert license_policy["policy"]["effective_require_license"] is True
        license_policy_read = tool_call(proc, "cevita_license_policy", {}, request_id=39)
        assert license_policy_read["policy"]["effective_enforcement"] == "hard_blocking"
        license_request = tool_call(
            proc,
            "cevita_license_request",
            {"customer": "MCP Smoke Tester", "plan": "tester", "write": True},
            request_id=33,
        )
        assert license_request["ok"] is True
        assert license_request["request"]["request_id"].startswith("CEVITA-REQ-")
        license_enforce = tool_call(
            proc,
            "cevita_license_enforce",
            {"required": True},
            request_id=34,
        )
        assert license_enforce["blocked"] is True
        license_policy_disable_for_following_smoke = tool_call(
            proc,
            "cevita_license_policy",
            {
                "write": True,
                "require_license": False,
                "edition": "tester",
                "activation_customer": "MCP Smoke Tester",
                "source": "mcp-smoke-test-following-gate",
            },
            request_id=40,
        )
        assert license_policy_disable_for_following_smoke["ok"] is True
        assert license_policy_disable_for_following_smoke["policy"]["effective_require_license"] is False
        issuer_status = tool_call(
            proc,
            "cevita_license_issuer_status",
            {"customer": "MCP Smoke Tester"},
            request_id=35,
        )
        assert issuer_status["ok"] is True
        assert "active_records" in issuer_status
        revoked = tool_call(
            proc,
            "cevita_license_revoke",
            {"license_id": "CEVITA-MCP-SMOKE-REVOKE-001", "reason": "mcp smoke test"},
            request_id=36,
        )
        assert revoked["revoked"] is True
        sync_rejected = tool_call(
            proc,
            "cevita_license_sync_revocations",
            {"url": "file:///not-allowed"},
            request_id=37,
        )
        assert sync_rejected["ok"] is False
        assert sync_rejected["reason"] == "url_must_be_http_or_https"
        customer_created = tool_call(
            proc,
            "cevita_license_customer_upsert",
            {
                "customer_id": "CEVITA-MCP-CUST-001",
                "name": "MCP Commercial Smoke",
                "email": "mcp-smoke@example.com",
            },
            request_id=43,
        )
        assert customer_created["customer"]["customer_id"] == "CEVITA-MCP-CUST-001"
        customer_status = tool_call(proc, "cevita_license_customer_status", {"customer_id": "CEVITA-MCP-CUST-001"}, request_id=44)
        assert customer_status["customer_count"] == 1
        order_created = tool_call(
            proc,
            "cevita_license_order_create",
            {
                "customer": "MCP Commercial Smoke",
                "customer_id": "CEVITA-MCP-CUST-001",
                "order_id": "CEVITA-MCP-ORDER-001",
                "plan": "commercial",
                "seats": 1,
                "amount_due": 50,
                "currency": "USD",
            },
            request_id=40,
        )
        assert order_created["created"] is True
        payment = tool_call(
            proc,
            "cevita_license_payment_record",
            {"order_id": "CEVITA-MCP-ORDER-001", "amount": 50, "currency": "USD", "payment_ref": "MCP-PAY-001"},
            request_id=45,
        )
        assert payment["order"]["payment_status"] == "paid"
        order_status = tool_call(proc, "cevita_license_order_status", {"order_id": "CEVITA-MCP-ORDER-001"}, request_id=41)
        assert order_status["orders"][0]["remaining_seats"] == 1
        order_renew = tool_call(
            proc,
            "cevita_license_order_renew",
            {"order_id": "CEVITA-MCP-ORDER-001", "seats": 2, "notes": "mcp smoke seat increase"},
            request_id=42,
        )
        assert order_renew["order"]["seats"] == 2

        cleanup = tool_call(
            proc,
            "cevita_cleanup_audit",
            {"project_root": str(repo), "write_report": True},
            request_id=11,
        )
        assert cleanup["ok"] is True
        assert "candidate_count" in cleanup

        print(
            json.dumps(
                {
                    "ok": True,
                    "tested": sorted(required),
                    "prompts": sorted(prompt_names),
                    "home": str(home),
                    "startup_report": startup["report_path"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    finally:
        proc.kill()
        proc.wait(timeout=10)


if __name__ == "__main__":
    main()




from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "cevita_core" if (ROOT / "cevita_core").exists() else Path(__file__).resolve().parents[1]
HOME = ROOT / "cevita_runtime_test"


def env() -> dict[str, str]:
    return {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUTF8": "1",
        "PYTHONPATH": str(CORE),
        "CEVITA_ACCEPT_DEV_LICENSES": "1",
        "CEVITA_INTERNAL_TEST_MODE": "1",
    }


def run_cmd(*args: str) -> str:
    cmd = [sys.executable, "-m", "cevita.cli", "--home", str(HOME), "--json", *args]
    result = subprocess.run(
        cmd,
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=env(),
    )
    if result.returncode != 0:
        raise AssertionError(f"command failed: {' '.join(cmd)}\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
    return result.stdout.strip()


def load_json(text: str):
    return json.loads(text)


def http_json(method: str, url: str, payload: dict | None = None, token: str = "") -> dict:
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Cevita-Issuer-Token"] = token
    request = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=10) as response:
            text = response.read().decode("utf-8")
            parsed = json.loads(text)
            parsed["_http_status"] = response.status
            return parsed
    except HTTPError as exc:
        text = exc.read().decode("utf-8")
        parsed = json.loads(text) if text.strip() else {"ok": False, "error": str(exc)}
        parsed["_http_status"] = exc.code
        return parsed


def assert_contains(text: str, needle: str) -> None:
    if needle not in text:
        raise AssertionError(f"expected {needle!r} in:\n{text[:2000]}")


def main() -> None:
    if HOME.exists():
        shutil.rmtree(HOME)

    init_payload = load_json(run_cmd("init"))
    assert init_payload["status"] == "ok"

    auth_payload = load_json(run_cmd("auth-init", "--password", "test-pass", "--force"))
    assert auth_payload["ok"] is True

    unlock_payload = load_json(run_cmd("auth-unlock", "--password", "test-pass", "--minutes", "30"))
    assert unlock_payload["ok"] is True

    grant_payload = load_json(
        run_cmd(
            "capability-grant",
            "--capability",
            "file.write",
            "--scope",
            str(HOME),
            "--risk",
            "L1",
            "--note",
            "test writable Cevita home",
        )
    )
    assert grant_payload["ok"] is True

    correction_payload = load_json(
        run_cmd(
            "learn-correction",
            "--project",
            "global",
            "--problem",
            "AI forgets the Chairman identity after a new conversation",
            "--correction",
            "New conversations must load Cevita Global Memory Kernel first",
            "--rule",
            "Every substantial task must call Cevita startup before acting",
        )
    )
    assert correction_payload["lesson_id"].startswith("mem-")

    search_payload = load_json(run_cmd("memory-search", "--query", "Global Memory Kernel", "--project", "global"))
    assert search_payload, "search should find the learned correction"

    vault_init = load_json(run_cmd("vault-init"))
    assert vault_init["ok"] is True
    assert "learning_vault" in vault_init["vault"]
    assert vault_init["market_benchmarking_track"] is True
    assert vault_init["official_benchmark_source_count"] >= 6

    benchmark_status = load_json(run_cmd("benchmark-status"))
    assert benchmark_status["ok"] is True
    assert benchmark_status["track_present"] is True
    assert benchmark_status["official_source_count"] >= 8

    benchmark_sync = load_json(
        run_cmd(
            "benchmark-sync",
            "--project",
            "global",
            "--task",
            "Smoke-test Cevita official competitor benchmarking and sync lessons into the local evolution plan",
        )
    )
    assert benchmark_sync["ok"] is True
    assert benchmark_sync["official_source_count"] >= 8
    assert benchmark_sync["benchmark_source"]["source_id"].startswith("src-")
    assert benchmark_sync["learning_plan"]["tasks"], benchmark_sync

    vault_plan = load_json(
        run_cmd(
            "vault-plan",
            "--project",
            "global",
            "--task",
            "Improve Cevita self-evolution, market benchmarking, competitor learning, self-purification, all-file layout gates, quality gates, and local knowledge inventory",
            "--limit",
            "8",
        )
    )
    assert vault_plan["tasks"], "vault plan should queue learning tasks"
    track_ids = {task["capability_id"] for task in vault_plan["tasks"]}
    assert "self_evolution_purification" in track_ids
    assert "market_benchmarking" in track_ids

    vault_ingest = load_json(
        run_cmd(
            "vault-ingest-text",
            "--project",
            "global",
            "--title",
            "Cevita smoke learning note",
            "--source",
            "smoke-test",
            "--text",
            "Cevita must store trusted sources in its local learning vault before claiming it learned them.",
            "--tags",
            "self-learning",
            "quality-gate",
        )
    )
    assert vault_ingest["source_id"].startswith("src-")

    queue_preview = load_json(run_cmd("vault-process-queue", "--project", "global", "--limit", "2", "--dry-run"))
    assert queue_preview["ok"] is True
    assert queue_preview["pending_before"] >= 2
    assert queue_preview["selected_count"] == 2

    queue_processed = load_json(run_cmd("vault-process-queue", "--project", "global", "--limit", "2"))
    assert queue_processed["ok"] is True
    assert queue_processed["processed_count"] == 2
    assert Path(queue_processed["status_file"]).exists()
    assert Path(queue_processed["knowledge_index_file"]).exists()
    assert all(Path(item["note_path"]).exists() for item in queue_processed["processed"])

    vault_after_process = load_json(run_cmd("vault-audit"))
    assert vault_after_process["queue_processed_count"] >= 2
    assert vault_after_process["knowledge_index_count"] >= 2

    evolution_cycle = load_json(run_cmd("evolution-cycle", "--project", "global", "--learning-limit", "1"))
    assert evolution_cycle["ok"] is True
    assert evolution_cycle["mode"] == "planned_only"
    assert Path(evolution_cycle["backlog_file"]).exists()
    assert any(task["key"] == "global:process-learning-queue" for task in evolution_cycle["planned_tasks"])
    evolution_cycle_execute = load_json(run_cmd("evolution-cycle", "--project", "global", "--learning-limit", "1", "--execute"))
    assert evolution_cycle_execute["ok"] is True
    assert evolution_cycle_execute["mode"] == "executed_safe_steps"
    assert evolution_cycle_execute["executed"][0]["action"] == "process_learning_queue"

    problem_record = load_json(
        run_cmd(
            "problem-record",
            "--project",
            "global",
            "--title",
            "Generated package can look successful while containing no files",
            "--detail",
            "Packaging must detect empty stage directories and too-small zip files before delivery.",
            "--source",
            "smoke-test",
            "--severity",
            "high",
            "--evidence",
            "package_stage_file_count",
            "zip_size_gate",
            "--expected-rule",
            "Every package build must verify stage file count, zip size and required terms.",
        )
    )
    assert problem_record["ok"] is True
    problem_id = problem_record["problem"]["problem_id"]
    problem_promote = load_json(
        run_cmd(
            "problem-promote",
            "--project",
            "global",
            "--problem-id",
            problem_id,
            "--correction",
            "Reject any generated package when stage file count or zip size is below threshold.",
            "--rule",
            "Package delivery is unfinished until stage file count, zip size, key files and old-name scans pass.",
            "--gate",
            "package-content-check",
        )
    )
    assert problem_promote["ok"] is True
    assert problem_promote["problem"]["status"] == "promoted"
    problem_verify = load_json(
        run_cmd(
            "problem-verify",
            "--problem-id",
            problem_id,
            "--passed",
            "--method",
            "smoke-test problem loop verification",
            "--evidence",
            "problem_loop_status",
            "package-content-check",
            "--notes",
            "Problem loop can record, promote and verify recurrence checks.",
        )
    )
    assert problem_verify["ok"] is True
    assert problem_verify["problem"]["status"] == "verified"
    problem_status = load_json(run_cmd("problem-loop-status", "--project", "global"))
    assert problem_status["ok"] is True
    assert problem_status["scores"]["remember_problems"] >= 75
    assert problem_status["scores"]["correct_problems"] >= 75
    assert problem_status["problem_counts"]["verified"] >= 1

    onboarding_dir = HOME / "onboarding_samples"
    onboarding_dir.mkdir(parents=True, exist_ok=True)
    (onboarding_dir / "work_habits.md").write_text(
        "Cevita / 能力进化体 must remember that PPT and Word files need quality gates.\n"
        "以后生成文件必须自检，中文宋体，English Times New Roman。\n",
        encoding="utf-8",
    )
    (onboarding_dir / "api_secret_token.txt").write_text("should be skipped\n", encoding="utf-8")
    onboarding_preview = load_json(
        run_cmd("onboarding-import", "--roots", str(onboarding_dir), "--project", "global", "--dry-run")
    )
    assert onboarding_preview["ok"] is True
    assert onboarding_preview["content_read"] is False
    assert onboarding_preview["candidate_count"] == 1
    assert onboarding_preview["requires_consent_token_for_import"] is True
    assert any(item["reason"] == "sensitive_name" for item in onboarding_preview["skipped_preview"])

    onboarding_blocked = load_json(run_cmd("onboarding-import", "--roots", str(onboarding_dir), "--project", "global"))
    assert onboarding_blocked["ok"] is False
    assert onboarding_blocked["content_read"] is False

    onboarding_consent = load_json(
        run_cmd(
            "onboarding-consent",
            "--purpose",
            "Smoke-test owner approved Cevita onboarding import",
            "--max-files",
            "10",
        )
    )
    assert onboarding_consent["ok"] is True
    assert onboarding_consent["confirmation_token"].startswith("CEVITA-ONBOARD-")
    onboarding_import = load_json(
        run_cmd(
            "onboarding-import",
            "--roots",
            str(onboarding_dir),
            "--project",
            "global",
            "--consent-token",
            onboarding_consent["confirmation_token"],
        )
    )
    assert onboarding_import["ok"] is True
    assert onboarding_import["content_read"] is True
    assert onboarding_import["profile"]["imported_count"] == 1
    assert Path(onboarding_import["profile_json"]).exists()
    assert Path(onboarding_import["profile_md"]).exists()

    asset_added = load_json(
        run_cmd(
            "asset-add",
            "--name",
            "FreeCAD",
            "--category",
            "cad",
            "--path",
            str(ROOT / "fake-FreeCAD.exe"),
            "--aliases",
            "CAD",
            "3D",
            "--tags",
            "cad",
            "design",
            "--notes",
            "smoke-test registered CAD asset",
            "--source",
            "smoke-test",
        )
    )
    assert asset_added["asset"]["name"] == "FreeCAD"

    asset_search = load_json(run_cmd("asset-search", "--query", "CAD", "--limit", "5"))
    assert asset_search["results"], asset_search

    asset_scan = load_json(run_cmd("asset-scan", "--no-memory"))
    assert asset_scan["ok"] is True
    assert "software_assets.json" in asset_scan["registry"]

    normalized = load_json(run_cmd("normalize-text", "--text", "Cevita 能力净化器 今天继续升级"))
    assert normalized["changed"] is True
    assert "能力进化体" in normalized["normalized"]
    literal = load_json(run_cmd("normalize-text", "--text", "这个题目就叫能力净化器"))
    assert literal["changed"] is False

    quality_probe = HOME / "quality_probe.txt"
    quality_probe.write_text("Cevita / 能力进化体 tester quality probe.\n", encoding="utf-8")
    quality_payload = load_json(
        run_cmd(
            "quality-gate",
            "--project",
            "global",
            "--paths",
            str(quality_probe),
            "--required-terms",
            "Cevita",
            "能力进化体",
        )
    )
    assert quality_payload["ok"] is True
    assert "quality_gate_" in quality_payload["report_path"]

    operating_rules = HOME / "core" / "operating_rules.md"
    operating_rules.write_text(
        operating_rules.read_text(encoding="utf-8-sig")
        + "\nCevita Delivery Evidence Protocol requires cleanup_audit evidence before final delivery.\n",
        encoding="utf-8-sig",
    )
    delivery_protocol = load_json(
        run_cmd("delivery-protocol", "--task", "smoke delivery", "--project-root", str(ROOT))
    )
    assert delivery_protocol["ok"] is True
    evidence_ids = {item["id"] for item in delivery_protocol["required_evidence"]}
    assert "build_or_syntax_check" in evidence_ids
    assert "cleanup_audit" in evidence_ids
    assert Path(delivery_protocol["report_path"]).exists()

    system_diag = load_json(run_cmd("system-diagnostics", "--no-report"))
    assert system_diag["ok"] is True
    assert "scheduled_task_count" in system_diag

    privacy = load_json(run_cmd("privacy-status"))
    assert privacy["local_only"] is True
    assert privacy["default_capture"]["file_content"] is False
    assert privacy["default_capture"]["network_upload"] is False
    assert "passwords" in privacy["blocked_categories"]

    resident_tick = load_json(run_cmd("resident-tick", "--roots", str(ROOT)))
    assert resident_tick["ok"] is True
    assert resident_tick["metadata"]["content_read"] is False
    assert resident_tick["memory_id"].startswith("mem-")
    assert Path(resident_tick["tree_path"]).exists()

    resident_status = load_json(run_cmd("resident-status"))
    assert resident_status["state"]["ticks"] >= 1
    assert Path(resident_status["memory_tree"]).exists()

    memory_tree = load_json(run_cmd("memory-tree-export"))
    assert memory_tree["ok"] is True
    assert memory_tree["soil"]["local_only"] is True
    assert memory_tree["soil"]["network_upload"] is False
    assert memory_tree["counts"]["roots"] >= 8
    assert memory_tree["growth"]["center"] is True
    assert memory_tree["growth"]["current_level"]["score"] >= 0
    growth_labels = {level["label"] for level in memory_tree["growth"]["levels"]}
    assert "Doctor-level / 博士级" in growth_labels
    assert "Industry Leader / 行业领先者" in growth_labels
    assert len(memory_tree["growth"]["growth_loops"]) >= 5

    startup_text = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(HOME),
            "startup",
            "--project",
            "global",
            "--task",
            "fresh process memory test",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=True,
        env=env(),
    ).stdout
    assert_contains(startup_text, "User title: \u4e3b\u5e2d")
    assert_contains(startup_text, "Public product name: Cevita / \u80fd\u529b\u8fdb\u5316\u4f53")
    assert_contains(startup_text, "Product identity rule: use only Cevita")
    assert_contains(startup_text, "Load the Global Memory Kernel before every task")
    assert_contains(startup_text, "## Learning Vault")
    assert_contains(startup_text, "## Activation / Anti-Copy Licensing")
    assert_contains(startup_text, "## Self-Evolution / Self-Purification")
    assert_contains(startup_text, "## Life Kernel / 生命内核")
    assert_contains(startup_text, "## Chairman File And Layout Hard Rules")
    assert_contains(startup_text, "## Software Assets")
    assert_contains(startup_text, "FreeCAD")

    evolution_payload = load_json(run_cmd("self-evolution-status"))
    assert evolution_payload["score"] >= 50
    assert evolution_payload["mode"] in {"assisted", "semi-automatic", "evidence-backed semi-automatic"}

    life_status = load_json(run_cmd("life-status", "--event", "smoke-test", "--task", "Cevita Life Kernel smoke test"))
    assert life_status["health"]["score"] >= 50
    assert life_status["emotion_state"]["dominant"] in life_status["emotion_state"]["values"]
    assert life_status["survival_pressure"]["learning_debt"] == life_status["evidence"]["vault"]["queue_pending_count"]
    assert life_status["survival_pressure"]["knowledge_index_count"] == life_status["evidence"]["vault"]["knowledge_index_count"]
    assert "life_state.json" in life_status["life_state_path"]

    life_tick = load_json(
        run_cmd(
            "life-tick",
            "--event",
            "smoke-task-complete",
            "--outcome",
            "ok",
            "--task",
            "Cevita Life Kernel tick smoke test",
        )
    )
    assert life_tick["memory_id"].startswith("mem-")

    fingerprint = load_json(run_cmd("license-fingerprint"))
    assert fingerprint["fingerprint"]
    assert len(fingerprint["short"]) == 16

    missing_license = load_json(run_cmd("license-status"))
    assert missing_license["valid"] is False
    assert missing_license["status"] == "missing"
    assert missing_license["enforcement"] == "available_not_hard_blocking"

    activation_request = load_json(
        run_cmd(
            "license-request",
            "--customer",
            "Smoke Tester",
            "--plan",
            "tester",
        )
    )
    assert activation_request["ok"] is True
    assert activation_request["request"]["request_id"].startswith("CEVITA-REQ-")
    assert Path(activation_request["request_file"]).exists()

    optional_enforce = load_json(run_cmd("license-enforce"))
    assert optional_enforce["ok"] is True
    assert optional_enforce["blocked"] is False

    required_missing = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(HOME),
            "--json",
            "license-enforce",
            "--required",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=env(),
    )
    assert required_missing.returncode == 2, required_missing.stdout
    assert load_json(required_missing.stdout)["blocked"] is True

    policy_home = ROOT / "cevita_runtime_license_policy_test"
    if policy_home.exists():
        shutil.rmtree(policy_home)
    policy_env = env()
    policy_env["CEVITA_REQUIRE_LICENSE"] = "0"
    policy_write = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(policy_home),
            "--json",
            "license-policy",
            "--write",
            "--require-license",
            "--edition",
            "commercial",
            "--activation-customer",
            "Policy Smoke Tester",
            "--source",
            "smoke-test",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=policy_env,
        check=True,
    )
    policy_payload = load_json(policy_write.stdout)
    assert policy_payload["policy"]["effective_require_license"] is True
    assert Path(policy_payload["policy_file"]).exists()
    policy_status = subprocess.run(
        [sys.executable, "-m", "cevita.cli", "--home", str(policy_home), "--json", "license-status"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=policy_env,
        check=True,
    )
    policy_status_payload = load_json(policy_status.stdout)
    assert policy_status_payload["required"] is True
    assert policy_status_payload["enforcement"] == "hard_blocking"
    policy_block = subprocess.run(
        [sys.executable, "-m", "cevita.cli", "--home", str(policy_home), "--json", "license-enforce"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=policy_env,
    )
    assert policy_block.returncode == 2, policy_block.stdout
    assert load_json(policy_block.stdout)["reason"] == "license_required_but_invalid"
    policy_issue = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(policy_home),
            "--json",
            "license-issue",
            "--customer",
            "Policy Smoke Tester",
            "--license-id",
            "CEVITA-POLICY-SMOKE-001",
            "--plan",
            "commercial",
            "--dev-insecure",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=policy_env,
        check=True,
    )
    assert load_json(policy_issue.stdout)["ok"] is True
    policy_pass = subprocess.run(
        [sys.executable, "-m", "cevita.cli", "--home", str(policy_home), "--json", "license-enforce"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=policy_env,
        check=True,
    )
    assert load_json(policy_pass.stdout)["blocked"] is False

    commercial_home = ROOT / "cevita_runtime_commercial_order_test"
    if commercial_home.exists():
        shutil.rmtree(commercial_home)
    commercial_env_1 = env()
    commercial_env_1["CEVITA_ALLOW_DEV_LICENSE_ISSUE"] = "1"
    commercial_env_1["CEVITA_INTERNAL_TEST_MODE"] = "1"
    commercial_env_1["CEVITA_TEST_MACHINE_ID"] = "commercial-smoke-machine-001"
    customer_upsert = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-customer-upsert",
            "--customer-id",
            "CEVITA-CUST-SMOKE-001",
            "--name",
            "Commercial Smoke Customer",
            "--email",
            "smoke@example.com",
            "--company",
            "Smoke Co",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    assert load_json(customer_upsert.stdout)["customer"]["customer_id"] == "CEVITA-CUST-SMOKE-001"
    customer_status = subprocess.run(
        [sys.executable, "-m", "cevita.cli", "--home", str(commercial_home), "--json", "license-customer-status", "--customer-id", "CEVITA-CUST-SMOKE-001"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    assert load_json(customer_status.stdout)["customer_count"] == 1
    paid_order_create = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-order-create",
            "--customer",
            "Commercial Smoke Customer",
            "--customer-id",
            "CEVITA-CUST-SMOKE-001",
            "--order-id",
            "CEVITA-ORDER-PAID-SMOKE-001",
            "--plan",
            "commercial",
            "--seats",
            "1",
            "--amount-due",
            "100",
            "--currency",
            "USD",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    assert load_json(paid_order_create.stdout)["order"]["payment_status"] == "unpaid"
    paid_order_request = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-request",
            "--customer",
            "Commercial Smoke Customer",
            "--plan",
            "commercial",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    paid_order_request_file = load_json(paid_order_request.stdout)["request_file"]
    unpaid_block = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-commercial-activate",
            "--order-id",
            "CEVITA-ORDER-PAID-SMOKE-001",
            "--activation-request",
            paid_order_request_file,
            "--license-id",
            "CEVITA-COMMERCIAL-PAID-SMOKE-001",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    assert load_json(unpaid_block.stdout)["reason"] == "payment_required"
    payment_record = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-payment-record",
            "--order-id",
            "CEVITA-ORDER-PAID-SMOKE-001",
            "--amount",
            "100",
            "--currency",
            "USD",
            "--provider",
            "manual",
            "--payment-ref",
            "PAY-SMOKE-001",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    assert load_json(payment_record.stdout)["order"]["payment_status"] == "paid"
    paid_activate = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-commercial-activate",
            "--order-id",
            "CEVITA-ORDER-PAID-SMOKE-001",
            "--activation-request",
            paid_order_request_file,
            "--license-id",
            "CEVITA-COMMERCIAL-PAID-SMOKE-001",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    assert load_json(paid_activate.stdout)["ok"] is True
    order_create = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-order-create",
            "--customer",
            "Commercial Smoke Customer",
            "--order-id",
            "CEVITA-ORDER-SMOKE-001",
            "--plan",
            "commercial",
            "--seats",
            "1",
            "--email",
            "smoke@example.com",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    assert load_json(order_create.stdout)["created"] is True
    commercial_request_1 = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-request",
            "--customer",
            "Commercial Smoke Customer",
            "--plan",
            "commercial",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    commercial_request_file_1 = load_json(commercial_request_1.stdout)["request_file"]
    commercial_activate_1 = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-commercial-activate",
            "--order-id",
            "CEVITA-ORDER-SMOKE-001",
            "--activation-request",
            commercial_request_file_1,
            "--license-id",
            "CEVITA-COMMERCIAL-SMOKE-001",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    assert load_json(commercial_activate_1.stdout)["ok"] is True

    commercial_env_2 = env()
    commercial_env_2["CEVITA_ALLOW_DEV_LICENSE_ISSUE"] = "1"
    commercial_env_2["CEVITA_INTERNAL_TEST_MODE"] = "1"
    commercial_env_2["CEVITA_TEST_MACHINE_ID"] = "commercial-smoke-machine-002"
    commercial_request_2 = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-request",
            "--customer",
            "Commercial Smoke Customer",
            "--plan",
            "commercial",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_2,
        check=True,
    )
    commercial_request_file_2 = load_json(commercial_request_2.stdout)["request_file"]
    commercial_blocked_2 = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-commercial-activate",
            "--order-id",
            "CEVITA-ORDER-SMOKE-001",
            "--activation-request",
            commercial_request_file_2,
            "--license-id",
            "CEVITA-COMMERCIAL-SMOKE-002",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_2,
        check=True,
    )
    assert load_json(commercial_blocked_2.stdout)["reason"] == "seat_limit_exceeded"
    commercial_renew = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-order-renew",
            "--order-id",
            "CEVITA-ORDER-SMOKE-001",
            "--seats",
            "2",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    assert load_json(commercial_renew.stdout)["order"]["seats"] == 2
    commercial_activate_2 = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-commercial-activate",
            "--order-id",
            "CEVITA-ORDER-SMOKE-001",
            "--activation-request",
            commercial_request_file_2,
            "--license-id",
            "CEVITA-COMMERCIAL-SMOKE-002",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_2,
        check=True,
    )
    assert load_json(commercial_activate_2.stdout)["ok"] is True
    commercial_status = subprocess.run(
        [sys.executable, "-m", "cevita.cli", "--home", str(commercial_home), "--json", "license-order-status", "--order-id", "CEVITA-ORDER-SMOKE-001"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    status_order = load_json(commercial_status.stdout)["orders"][0]
    assert status_order["active_machine_count"] == 2
    commercial_revoke_1 = subprocess.run(
        [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(commercial_home),
            "--json",
            "license-revoke",
            "--license-id",
            "CEVITA-COMMERCIAL-SMOKE-001",
            "--reason",
            "commercial smoke release seat",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    assert load_json(commercial_revoke_1.stdout)["revoked"] is True
    commercial_status_after_revoke = subprocess.run(
        [sys.executable, "-m", "cevita.cli", "--home", str(commercial_home), "--json", "license-order-status", "--order-id", "CEVITA-ORDER-SMOKE-001"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        env=commercial_env_1,
        check=True,
    )
    assert load_json(commercial_status_after_revoke.stdout)["orders"][0]["active_machine_count"] == 1

    issued_license = load_json(
        run_cmd(
            "license-issue",
            "--customer",
            "Smoke Tester",
            "--license-id",
            "CEVITA-SMOKE-001",
            "--plan",
            "tester",
            "--dev-insecure",
        )
    )
    assert issued_license["ok"] is True
    assert issued_license["license"]["machine_fingerprint_short"] == fingerprint["short"]
    assert issued_license["license"]["signature_algorithm"] == "hmac-sha256-dev"

    active_license = load_json(run_cmd("license-status"))
    assert active_license["valid"] is True
    assert active_license["license"]["license_id"] == "CEVITA-SMOKE-001"

    required_active = load_json(run_cmd("license-enforce", "--required"))
    assert required_active["ok"] is True
    assert required_active["blocked"] is False

    private_key = os.environ.get("CEVITA_LICENSE_PRIVATE_KEY_FILE")
    if private_key and Path(private_key).exists():
        rsa_home = ROOT / "cevita_runtime_rsa_test"
        if rsa_home.exists():
            shutil.rmtree(rsa_home)
        rsa_env = env()
        rsa_env.pop("CEVITA_ACCEPT_DEV_LICENSES", None)
        rsa_env["CEVITA_LICENSE_PRIVATE_KEY_FILE"] = private_key
        rsa_cmd = [
            sys.executable,
            "-m",
            "cevita.cli",
            "--home",
            str(rsa_home),
            "--json",
            "license-issue",
            "--customer",
            "RSA Smoke Tester",
            "--license-id",
            "CEVITA-RSA-SMOKE-001",
            "--plan",
            "tester",
        ]
        rsa_result = subprocess.run(
            rsa_cmd,
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            env=rsa_env,
        )
        if rsa_result.returncode != 0:
            raise AssertionError(rsa_result.stderr or rsa_result.stdout)
        rsa_issue = load_json(rsa_result.stdout)
        assert rsa_issue["ok"] is True
        assert rsa_issue["license"]["signature_algorithm"] == "rs256-pkcs1-v1_5"
        rsa_status = subprocess.run(
            [sys.executable, "-m", "cevita.cli", "--home", str(rsa_home), "--json", "license-status"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            env=rsa_env,
            check=True,
        )
        assert load_json(rsa_status.stdout)["valid"] is True

        remote_home = ROOT / "cevita_runtime_rsa_remote_test"
        if remote_home.exists():
            shutil.rmtree(remote_home)
        remote_env = env()
        remote_env.pop("CEVITA_ACCEPT_DEV_LICENSES", None)
        remote_env["CEVITA_TEST_MACHINE_ID"] = "remote-smoke-machine-001"
        remote_request = subprocess.run(
            [
                sys.executable,
                "-m",
                "cevita.cli",
                "--home",
                str(remote_home),
                "--json",
                "license-request",
                "--customer",
                "Remote RSA Smoke Tester",
                "--plan",
                "tester",
            ],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            env=remote_env,
            check=True,
        )
        remote_request_payload = load_json(remote_request.stdout)
        remote_request_file = remote_request_payload["request_file"]
        remote_license_file = str(rsa_home / "permissions" / "remote_rsa_license.json")
        remote_issue = subprocess.run(
            [
                sys.executable,
                "-m",
                "cevita.cli",
                "--home",
                str(rsa_home),
                "--json",
                "license-issue",
                "--customer",
                "Remote RSA Smoke Tester",
                "--license-id",
                "CEVITA-RSA-REMOTE-001",
                "--plan",
                "tester",
                "--activation-request",
                remote_request_file,
                "--out",
                remote_license_file,
                "--max-machines",
                "1",
            ],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            env=rsa_env,
            check=True,
        )
        remote_issue_payload = load_json(remote_issue.stdout)
        assert remote_issue_payload["ok"] is True
        assert remote_issue_payload["license"]["activation_request_id"] == remote_request_payload["request"]["request_id"]
        assert remote_issue_payload["license"]["machine_fingerprint_short"] == remote_request_payload["request"]["machine_fingerprint"]["short"]
        assert remote_issue_payload["issuer_ledger"]["active_record_count"] >= 1

        remote_install = subprocess.run(
            [sys.executable, "-m", "cevita.cli", "--home", str(remote_home), "--json", "license-install", "--source", remote_license_file],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            env=remote_env,
            check=True,
        )
        assert load_json(remote_install.stdout)["ok"] is True
        remote_status = subprocess.run(
            [sys.executable, "-m", "cevita.cli", "--home", str(remote_home), "--json", "license-status"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            env=remote_env,
            check=True,
        )
        assert load_json(remote_status.stdout)["valid"] is True

        second_remote_home = ROOT / "cevita_runtime_rsa_remote_test_2"
        if second_remote_home.exists():
            shutil.rmtree(second_remote_home)
        second_remote_env = env()
        second_remote_env.pop("CEVITA_ACCEPT_DEV_LICENSES", None)
        second_remote_env["CEVITA_TEST_MACHINE_ID"] = "remote-smoke-machine-002"
        second_remote_request = subprocess.run(
            [
                sys.executable,
                "-m",
                "cevita.cli",
                "--home",
                str(second_remote_home),
                "--json",
                "license-request",
                "--customer",
                "Remote RSA Smoke Tester",
                "--plan",
                "tester",
            ],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            env=second_remote_env,
            check=True,
        )
        blocked_issue = subprocess.run(
            [
                sys.executable,
                "-m",
                "cevita.cli",
                "--home",
                str(rsa_home),
                "--json",
                "license-issue",
                "--customer",
                "Remote RSA Smoke Tester",
                "--license-id",
                "CEVITA-RSA-REMOTE-002",
                "--plan",
                "tester",
                "--activation-request",
                load_json(second_remote_request.stdout)["request_file"],
                "--max-machines",
                "1",
            ],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            env=rsa_env,
            check=True,
        )
        blocked_payload = load_json(blocked_issue.stdout)
        assert blocked_payload["ok"] is False
        assert blocked_payload["reason"] == "seat_limit_exceeded"

        issuer_status = subprocess.run(
            [sys.executable, "-m", "cevita.cli", "--home", str(rsa_home), "--json", "license-issuer-status", "--customer", "Remote RSA Smoke Tester"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            env=rsa_env,
            check=True,
        )
        assert load_json(issuer_status.stdout)["active_records"] == 1
        revoke_remote = subprocess.run(
            [
                sys.executable,
                "-m",
                "cevita.cli",
                "--home",
                str(rsa_home),
                "--json",
                "license-revoke",
                "--license-id",
                "CEVITA-RSA-REMOTE-001",
                "--reason",
                "smoke test revocation",
            ],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            env=rsa_env,
            check=True,
        )
        assert load_json(revoke_remote.stdout)["revoked"] is True
        shutil.copyfile(rsa_home / "permissions" / "license_revocations.json", remote_home / "permissions" / "license_revocations.json")
        revoked_status = subprocess.run(
            [sys.executable, "-m", "cevita.cli", "--home", str(remote_home), "--json", "license-status"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            env=remote_env,
            check=True,
        )
        revoked_payload = load_json(revoked_status.stdout)
        assert revoked_payload["valid"] is False
        assert revoked_payload["reason"] == "revoked"

        server_home = ROOT / "cevita_runtime_license_server_test"
        server_client_home = ROOT / "cevita_runtime_license_server_client_test"
        server_client_home_2 = ROOT / "cevita_runtime_license_server_client_test_2"
        server_customer_home = ROOT / "cevita_runtime_license_server_customer_test"
        server_customer_home_2 = ROOT / "cevita_runtime_license_server_customer_test_2"
        for cleanup_home in [server_home, server_client_home, server_client_home_2, server_customer_home, server_customer_home_2]:
            if cleanup_home.exists():
                shutil.rmtree(cleanup_home)
        server_update_package = server_home / "release" / "Cevita_server_smoke_update.zip"
        server_update_package.parent.mkdir(parents=True, exist_ok=True)
        server_update_package.write_bytes(b"Cevita server update package smoke test\n")
        server_update_manifest = server_home / "release" / "latest.json"
        update_manifest_create = subprocess.run(
            [
                sys.executable,
                "-m",
                "cevita.cli",
                "--json",
                "update-manifest",
                "--package",
                str(server_update_package),
                "--version",
                "9.9.9",
                "--download-url",
                str(server_update_package),
                "--out",
                str(server_update_manifest),
                "--release-notes",
                "Server smoke update.",
            ],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            env=rsa_env,
            check=True,
        )
        assert load_json(update_manifest_create.stdout)["ok"] is True
        server_token = "cevita-smoke-token"
        server_proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "cevita.cli",
                "--home",
                str(server_home),
                "license-server",
                "--host",
                "127.0.0.1",
                "--port",
                "0",
                "--private-key",
                private_key,
                "--issuer-token",
                server_token,
                "--update-manifest",
                str(server_update_manifest),
                "--quiet",
            ],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=rsa_env,
        )
        try:
            assert server_proc.stdout is not None
            server_line = server_proc.stdout.readline().strip()
            server_info = load_json(server_line)
            assert server_info["server"] == "cevita-license-server"
            server_url = server_info["url"]
            assert http_json("GET", f"{server_url}/health")["ok"] is True
            server_update = http_json("GET", f"{server_url}/updates/latest")
            assert server_update["product"] == "Cevita"
            assert server_update["latest_version"] == "9.9.9"

            server_client_env = env()
            server_client_env.pop("CEVITA_ACCEPT_DEV_LICENSES", None)
            server_client_env["CEVITA_TEST_MACHINE_ID"] = "license-server-client-001"
            server_request = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cevita.cli",
                    "--home",
                    str(server_client_home),
                    "--json",
                    "license-request",
                    "--customer",
                    "Server Smoke Tester",
                    "--plan",
                    "tester",
                ],
                cwd=ROOT,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                env=server_client_env,
                check=True,
            )
            server_request_payload = load_json(server_request.stdout)
            server_issue = http_json(
                "POST",
                f"{server_url}/activation/issue",
                {
                    "activation_request": server_request_payload["request"],
                    "customer": "Server Smoke Tester",
                    "license_id": "CEVITA-SERVER-SMOKE-001",
                    "plan": "tester",
                    "max_machines": 1,
                },
                token=server_token,
            )
            assert server_issue["ok"] is True
            assert server_issue["license"]["machine_fingerprint_short"] == server_request_payload["request"]["machine_fingerprint"]["short"]
            server_license_file = server_client_home / "server_license.json"
            server_license_file.write_text(json.dumps(server_issue["license"], ensure_ascii=False, indent=2), encoding="utf-8")
            server_install = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cevita.cli",
                    "--home",
                    str(server_client_home),
                    "--json",
                    "license-install",
                    "--source",
                    str(server_license_file),
                ],
                cwd=ROOT,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                env=server_client_env,
                check=True,
            )
            assert load_json(server_install.stdout)["ok"] is True

            customer_order = http_json(
                "POST",
                f"{server_url}/commercial/order/create",
                {
                    "customer": "Server Customer Activation",
                    "order_id": "CEVITA-SERVER-CUSTOMER-ORDER-001",
                    "plan": "commercial",
                    "seats": 1,
                    "amount_due": 25,
                    "currency": "USD",
                },
                token=server_token,
            )
            assert customer_order["ok"] is True
            customer_activation_key = customer_order["activation_key"]
            assert customer_activation_key.startswith("CEVITA-ACT-")
            paid_customer_order = http_json(
                "POST",
                f"{server_url}/commercial/payment/record",
                {
                    "order_id": "CEVITA-SERVER-CUSTOMER-ORDER-001",
                    "amount": 25,
                    "currency": "USD",
                    "provider": "manual",
                    "payment_ref": "PAY-SERVER-CUSTOMER-001",
                },
                token=server_token,
            )
            assert paid_customer_order["order"]["payment_status"] == "paid"

            server_customer_env = env()
            server_customer_env.pop("CEVITA_ACCEPT_DEV_LICENSES", None)
            server_customer_env["CEVITA_TEST_MACHINE_ID"] = "license-server-customer-001"
            online_activate = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cevita.cli",
                    "--home",
                    str(server_customer_home),
                    "--json",
                    "license-online-activate",
                    "--server-url",
                    server_url,
                    "--order-id",
                    "CEVITA-SERVER-CUSTOMER-ORDER-001",
                    "--activation-key",
                    customer_activation_key,
                    "--customer",
                    "Server Customer Activation",
                ],
                cwd=ROOT,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                env=server_customer_env,
                check=True,
            )
            assert load_json(online_activate.stdout)["activated"] is True

            server_customer_env_2 = env()
            server_customer_env_2.pop("CEVITA_ACCEPT_DEV_LICENSES", None)
            server_customer_env_2["CEVITA_TEST_MACHINE_ID"] = "license-server-customer-002"
            online_blocked = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cevita.cli",
                    "--home",
                    str(server_customer_home_2),
                    "--json",
                    "license-online-activate",
                    "--server-url",
                    server_url,
                    "--order-id",
                    "CEVITA-SERVER-CUSTOMER-ORDER-001",
                    "--activation-key",
                    customer_activation_key,
                    "--customer",
                    "Server Customer Activation",
                ],
                cwd=ROOT,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                env=server_customer_env_2,
                check=True,
            )
            assert load_json(online_blocked.stdout)["reason"] == "seat_limit_exceeded"

            server_client_env_2 = env()
            server_client_env_2.pop("CEVITA_ACCEPT_DEV_LICENSES", None)
            server_client_env_2["CEVITA_TEST_MACHINE_ID"] = "license-server-client-002"
            server_request_2 = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cevita.cli",
                    "--home",
                    str(server_client_home_2),
                    "--json",
                    "license-request",
                    "--customer",
                    "Server Smoke Tester",
                    "--plan",
                    "tester",
                ],
                cwd=ROOT,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                env=server_client_env_2,
                check=True,
            )
            blocked_server_issue = http_json(
                "POST",
                f"{server_url}/activation/issue",
                {
                    "activation_request": load_json(server_request_2.stdout)["request"],
                    "customer": "Server Smoke Tester",
                    "license_id": "CEVITA-SERVER-SMOKE-002",
                    "plan": "tester",
                    "max_machines": 1,
                },
                token=server_token,
            )
            assert blocked_server_issue["ok"] is False
            assert blocked_server_issue["reason"] == "seat_limit_exceeded"
            assert blocked_server_issue["_http_status"] == 409

            server_revoke = http_json(
                "POST",
                f"{server_url}/license/revoke",
                {"license_id": "CEVITA-SERVER-SMOKE-001", "reason": "server smoke revocation"},
                token=server_token,
            )
            assert server_revoke["revoked"] is True
            sync_result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cevita.cli",
                    "--home",
                    str(server_client_home),
                    "--json",
                    "license-sync-revocations",
                    "--url",
                    f"{server_url}/revocations",
                ],
                cwd=ROOT,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                env=server_client_env,
                check=True,
            )
            assert load_json(sync_result.stdout)["synced"] is True
            server_revoked_status = subprocess.run(
                [sys.executable, "-m", "cevita.cli", "--home", str(server_client_home), "--json", "license-status"],
                cwd=ROOT,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                env=server_client_env,
                check=True,
            )
            assert load_json(server_revoked_status.stdout)["reason"] == "revoked"
        finally:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server_proc.kill()
                server_proc.wait(timeout=10)

    preflight_payload = load_json(
        run_cmd("permission-preflight", "--actions", "file.write", "--paths", str(HOME / "core" / "global_memory_kernel.md"))
    )
    assert preflight_payload["allowed"] is True
    assert preflight_payload["risk_level"] == "L1"

    high_risk_payload = load_json(run_cmd("permission-preflight", "--actions", "system.install", "--paths", str(HOME)))
    assert high_risk_payload["allowed"] is True
    assert high_risk_payload["blocking_type"] == "OWNER_SESSION_ACTIVE"

    permission_request = load_json(
        run_cmd(
            "permission-request",
            "--actions",
            "system.install",
            "--paths",
            str(HOME),
            "--purpose",
            "Smoke-test owner decision loop for high-risk installer action",
            "--minutes",
            "30",
        )
    )
    assert permission_request["ok"] is True
    assert permission_request["request"]["status"] == "pending"
    request_id = permission_request["request"]["request_id"]
    permission_request_status = load_json(run_cmd("permission-request-status", "--request-id", request_id))
    assert permission_request_status["request"]["status"] == "pending"
    permission_approval = load_json(
        run_cmd(
            "permission-approve",
            "--request-id",
            request_id,
            "--password",
            "test-pass",
            "--minutes",
            "30",
            "--note",
            "smoke-test approval",
        )
    )
    assert permission_approval["ok"] is True
    assert permission_approval["request"]["status"] == "approved"
    assert permission_approval["grants"], permission_approval

    denied_request = load_json(
        run_cmd(
            "permission-request",
            "--actions",
            "system.settings",
            "--paths",
            str(HOME),
            "--purpose",
            "Smoke-test denial branch",
        )
    )
    denied_id = denied_request["request"]["request_id"]
    denied_payload = load_json(run_cmd("permission-deny", "--request-id", denied_id, "--reason", "smoke-test denial"))
    assert denied_payload["ok"] is True
    assert denied_payload["request"]["status"] == "denied"

    prompt_request = load_json(
        run_cmd(
            "permission-request",
            "--actions",
            "file.write",
            "--paths",
            str(HOME / "reports" / "permission_prompt_probe.txt"),
            "--purpose",
            "Smoke-test no-GUI prompt fallback",
        )
    )
    prompt_fallback = load_json(run_cmd("permission-prompt", "--request-id", prompt_request["request"]["request_id"], "--no-gui"))
    assert prompt_fallback["ok"] is True
    assert prompt_fallback["mode"] == "no_gui"

    print(
        json.dumps(
            {
                "ok": True,
                "tested": [
                    "init",
                    "owner password",
                    "owner session",
                    "capability grant",
                    "correction learning",
                    "fresh-process startup memory",
                    "learning vault init/plan/ingest/process queue",
                    "bounded self-evolution cycle backlog",
                    "discover-remember-correct problem loop",
                    "owner-consented onboarding import",
                    "official benchmark status/sync",
                    "life kernel status/tick",
                    "machine-bound licensing",
                    "activation request and license enforcement",
                    "persistent commercial license policy guard",
                    "commercial customer and payment ledger",
                    "commercial order seat ledger and activation guard",
                    "RSA remote activation request issuing",
                    "issuer ledger seat limit",
                    "license revocation enforcement",
                    "local activation server issue/revoke/sync",
                    "customer online activation server endpoint",
                    "update manifest server endpoint",
                    "self-evolution status",
                    "software asset add/search/scan",
                    "contextual speech normalizer",
                    "deliverable quality gate",
                    "system diagnostics",
                    "resident privacy policy",
                    "resident memory tree",
                    "self-learning growth trunk",
                    "permission preflight",
                    "permission request approval loop",
                ],
                "home": str(HOME),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()


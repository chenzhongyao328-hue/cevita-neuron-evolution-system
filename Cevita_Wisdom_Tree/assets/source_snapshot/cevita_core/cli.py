from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import __version__
from .auth import (
    grant_capability,
    init_owner_password,
    list_capabilities,
    revoke_capability,
    revoke_owner_session,
    unlock_owner_session,
)
from .asset_registry import (
    register_software_asset,
    scan_software_assets,
    search_software_assets,
)
from .config import CevitaPaths
from .context import build_startup_pack
from .cleanup import audit_cleanup, run_cleanup
from .delivery_protocol import audit_delivery_protocol
from .evolution_cycle import run_evolution_cycle
from .graph_export import export_neuron_graph
from .learning import learn_correction
from .learning_vault import (
    audit_learning_vault,
    benchmark_status,
    create_learning_plan,
    fetch_url,
    ingest_text,
    init_learning_vault,
    process_learning_queue,
    sync_benchmark_learning,
)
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
    install_license,
    issue_license,
    issuer_status,
    read_license_policy,
    license_status,
    machine_fingerprint,
    revoke_license,
    sync_revocations,
    write_license_policy,
)
from .update import check_for_update, download_update, write_update_manifest
from .life_kernel import audit_life_kernel, life_tick
from .onboarding import create_onboarding_consent, import_onboarding_history
from .permission_requests import (
    approve_permission_request,
    create_permission_request,
    deny_permission_request,
    permission_request_status,
    prompt_permission_request,
)
from .permissions import preflight
from .privacy import privacy_status, set_codex_follow_consent, set_idle_gpu_learning_consent
from .problem_loop import problem_loop_status, promote_problem, record_problem, verify_problem
from .quality_gate import audit_deliverables
from .memory_tree import export_memory_tree
from .mini_model import assess_task, mini_model_status, run_idle_evolution_cycle, update_mini_model
from .resident import resident_run, resident_status, resident_tick
from .self_check import run_self_check
from .self_evolution import audit_self_evolution
from .store import MemoryRecord, CevitaStore, utc_now
from .system_diagnostics import audit_system_noise
from .text_normalizer import normalize_chairman_text


LICENSE_GATE_EXEMPT_COMMANDS = {"init", "version", "update-manifest"}


def _paths(args: argparse.Namespace) -> CevitaPaths:
    return CevitaPaths.from_home(getattr(args, "home", None))


def _print(payload: object, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        if isinstance(payload, str):
            print(payload)
        else:
            print(json.dumps(payload, ensure_ascii=False, indent=2))


def cmd_init(args: argparse.Namespace) -> None:
    paths = _paths(args)
    CevitaStore(paths).init()
    _print({"status": "ok", "home": str(paths.home), "version": __version__}, args.json)


def cmd_memory_add(args: argparse.Namespace) -> None:
    store = CevitaStore(_paths(args))
    memory_id = store.add_memory(
        MemoryRecord(
            type=args.type,
            project=args.project,
            text=args.text,
            source=args.source,
            confidence=args.confidence,
        )
    )
    audit_id = store.write_audit(
        event="memory.add",
        action="memory.add",
        target=memory_id,
        risk_level="L1",
        result="ok",
        reason=f"added {args.type} memory",
        evidence=[memory_id],
    )
    _print({"memory_id": memory_id, "audit_id": audit_id}, args.json)


def cmd_memory_search(args: argparse.Namespace) -> None:
    store = CevitaStore(_paths(args))
    rows = store.search_memory(args.query, project=args.project, limit=args.limit, type_=args.type)
    _print(rows, args.json)


def cmd_startup(args: argparse.Namespace) -> None:
    paths = _paths(args)
    pack = build_startup_pack(paths, project=args.project, task_text=args.task, cwd=args.cwd)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(pack, encoding="utf-8-sig", newline="\n")
        _print({"status": "ok", "startup_pack": str(out)}, args.json)
    else:
        _print(pack, args.json)


def cmd_permission_preflight(args: argparse.Namespace) -> None:
    result = preflight(args.actions, paths=args.paths, cevita_paths=_paths(args))
    _print(result.__dict__, args.json)


def cmd_permission_request(args: argparse.Namespace) -> None:
    payload = create_permission_request(
        _paths(args),
        actions=args.actions,
        target_paths=args.paths,
        purpose=args.purpose,
        requester=args.requester,
        minutes=args.minutes,
    )
    if args.prompt:
        payload["prompt_result"] = prompt_permission_request(
            _paths(args),
            request_id=payload["request"]["request_id"],
            minutes=args.approve_minutes,
            no_gui=args.no_gui,
        )
    _print(payload, args.json)


def cmd_permission_request_status(args: argparse.Namespace) -> None:
    payload = permission_request_status(_paths(args), request_id=args.request_id)
    _print(payload, args.json)


def cmd_permission_approve(args: argparse.Namespace) -> None:
    payload = approve_permission_request(
        _paths(args),
        request_id=args.request_id,
        password=args.password,
        minutes=args.minutes,
        note=args.note,
    )
    _print(payload, args.json)


def cmd_permission_deny(args: argparse.Namespace) -> None:
    payload = deny_permission_request(_paths(args), request_id=args.request_id, reason=args.reason)
    _print(payload, args.json)


def cmd_permission_prompt(args: argparse.Namespace) -> None:
    payload = prompt_permission_request(
        _paths(args),
        request_id=args.request_id,
        password=args.password,
        minutes=args.minutes,
        no_gui=args.no_gui,
    )
    _print(payload, args.json)


def cmd_normalize_text(args: argparse.Namespace) -> None:
    payload = normalize_chairman_text(
        args.text,
        force_cevita_context=args.force_cevita_context,
    ).to_dict()
    _print(payload, args.json)


def cmd_learn_correction(args: argparse.Namespace) -> None:
    store = CevitaStore(_paths(args))
    payload = learn_correction(
        store,
        project=args.project,
        problem=args.problem,
        chairman_correction=args.correction,
        new_rule=args.rule,
        source=args.source,
    )
    _print(payload, args.json)


def cmd_auth_init(args: argparse.Namespace) -> None:
    payload = init_owner_password(_paths(args), args.password, overwrite=args.force)
    _print(payload, args.json)


def cmd_auth_unlock(args: argparse.Namespace) -> None:
    payload = unlock_owner_session(_paths(args), args.password, minutes=args.minutes)
    _print(payload, args.json)


def cmd_auth_revoke(args: argparse.Namespace) -> None:
    payload = revoke_owner_session(_paths(args))
    _print(payload, args.json)


def cmd_capability_grant(args: argparse.Namespace) -> None:
    payload = grant_capability(
        _paths(args),
        capability=args.capability,
        scope=args.scope,
        risk=args.risk,
        minutes=args.minutes,
        note=args.note,
    )
    _print(payload, args.json)


def cmd_capability_list(args: argparse.Namespace) -> None:
    payload = list_capabilities(_paths(args))
    _print(payload, args.json)


def cmd_capability_revoke(args: argparse.Namespace) -> None:
    payload = revoke_capability(_paths(args), args.grant_id)
    _print(payload, args.json)


def cmd_self_check(args: argparse.Namespace) -> None:
    payload = run_self_check(
        _paths(args),
        project_root=args.project_root,
        write_report=not args.no_report,
    )
    _print(payload, args.json)


def cmd_delivery_protocol(args: argparse.Namespace) -> None:
    payload = audit_delivery_protocol(
        _paths(args),
        task=args.task,
        project_root=args.project_root,
        write_report=not args.no_report,
    )
    _print(payload, args.json)


def cmd_self_evolution(args: argparse.Namespace) -> None:
    payload = audit_self_evolution(
        _paths(args),
        write_report=not args.no_report,
    )
    _print(payload, args.json)


def cmd_life_status(args: argparse.Namespace) -> None:
    payload = audit_life_kernel(
        _paths(args),
        event=args.event,
        outcome=args.outcome,
        task=args.task,
        write_report=not args.no_report,
    )
    _print(payload, args.json)


def cmd_life_tick(args: argparse.Namespace) -> None:
    payload = life_tick(
        _paths(args),
        event=args.event,
        outcome=args.outcome,
        task=args.task,
        write_report=not args.no_report,
        write_memory=not args.no_memory,
    )
    _print(payload, args.json)


def cmd_evolution_cycle(args: argparse.Namespace) -> None:
    payload = run_evolution_cycle(
        _paths(args),
        project=args.project,
        execute=args.execute,
        learning_limit=args.learning_limit,
        write_report=not args.no_report,
    )
    _print(payload, args.json)


def cmd_mini_model_status(args: argparse.Namespace) -> None:
    payload = mini_model_status(
        _paths(args),
        refresh_if_missing=not args.no_refresh,
    )
    _print(payload, args.json)


def cmd_mini_model_update(args: argparse.Namespace) -> None:
    payload = update_mini_model(
        _paths(args),
        project=args.project,
        project_root=args.project_root,
        reason=args.reason,
        write_report=not args.no_report,
        write_memory=not args.no_memory,
    )
    _print(payload, args.json)


def cmd_task_self_check(args: argparse.Namespace) -> None:
    payload = assess_task(
        _paths(args),
        task=args.task,
        project=args.project,
        limit=args.limit,
    )
    _print(payload, args.json)


def cmd_idle_evolution_cycle(args: argparse.Namespace) -> None:
    payload = run_idle_evolution_cycle(
        _paths(args),
        project=args.project,
        project_root=args.project_root,
        roots=args.roots,
        execute=args.execute,
        force=args.force,
        learning_limit=args.learning_limit,
        write_report=not args.no_report,
    )
    _print(payload, args.json)


def cmd_local_compute_status(args: argparse.Namespace) -> None:
    paths = _paths(args)
    privacy = privacy_status(paths)
    payload = local_compute_status(paths, policy={"local_compute": privacy.get("local_compute", {})})
    if args.write_report:
        payload["report_path"] = write_local_compute_report(paths, payload)
    _print(payload, args.json)


def cmd_problem_loop_status(args: argparse.Namespace) -> None:
    payload = problem_loop_status(
        _paths(args),
        project=args.project,
        write_report=not args.no_report,
    )
    _print(payload, args.json)


def cmd_problem_record(args: argparse.Namespace) -> None:
    payload = record_problem(
        _paths(args),
        project=args.project,
        title=args.title,
        detail=args.detail,
        source=args.source,
        severity=args.severity,
        evidence=args.evidence or [],
        expected_rule=args.expected_rule,
    )
    _print(payload, args.json)


def cmd_problem_promote(args: argparse.Namespace) -> None:
    payload = promote_problem(
        _paths(args),
        problem_id=args.problem_id,
        chairman_correction=args.correction,
        new_rule=args.rule,
        project=args.project,
        gate=args.gate,
    )
    _print(payload, args.json)


def cmd_problem_verify(args: argparse.Namespace) -> None:
    payload = verify_problem(
        _paths(args),
        problem_id=args.problem_id,
        passed=args.passed,
        method=args.method,
        evidence=args.evidence or [],
        notes=args.notes,
    )
    _print(payload, args.json)


def cmd_license_fingerprint(args: argparse.Namespace) -> None:
    _print(machine_fingerprint(), args.json)


def cmd_license_status(args: argparse.Namespace) -> None:
    _print(license_status(_paths(args)), args.json)


def cmd_license_policy(args: argparse.Namespace) -> None:
    if args.write:
        payload = write_license_policy(
            _paths(args),
            require_license=args.require_license,
            edition=args.edition,
            activation_customer=args.activation_customer,
            source=args.source,
            reason=args.reason,
        )
    else:
        payload = {"ok": True, "policy": read_license_policy(_paths(args))}
    _print(payload, args.json)


def cmd_license_request(args: argparse.Namespace) -> None:
    _print(
        activation_request(
            _paths(args),
            customer=args.customer,
            plan=args.plan,
            write=not args.no_write,
        ),
        args.json,
    )


def cmd_license_enforce(args: argparse.Namespace) -> None:
    payload = enforce_license(_paths(args), required=True if args.required else None)
    _print(payload, args.json)
    if payload.get("blocked"):
        raise SystemExit(2)


def cmd_license_issue(args: argparse.Namespace) -> None:
    payload = issue_license(
        _paths(args),
        customer=args.customer,
        license_id=args.license_id,
        plan=args.plan,
        expires_at=args.expires_at,
        features=args.features,
        max_machines=args.max_machines,
        seat_scope=args.seat_scope,
        private_key_file=args.private_key,
        activation_request_source=args.activation_request,
        output_file=args.out,
        allow_dev_insecure=args.dev_insecure,
        write=not args.no_write,
    )
    _print(payload, args.json)


def cmd_license_install(args: argparse.Namespace) -> None:
    _print(install_license(_paths(args), args.source), args.json)


def cmd_license_customer_upsert(args: argparse.Namespace) -> None:
    _print(
        commercial_customer_upsert(
            _paths(args),
            customer_id=args.customer_id,
            name=args.name,
            email=args.email,
            company=args.company,
            phone=args.phone,
            status=args.status,
            notes=args.notes,
        ),
        args.json,
    )


def cmd_license_customer_status(args: argparse.Namespace) -> None:
    _print(commercial_customer_status(_paths(args), customer_id=args.customer_id, email=args.email), args.json)


def cmd_license_order_create(args: argparse.Namespace) -> None:
    _print(
        commercial_order_create(
            _paths(args),
            customer=args.customer,
            order_id=args.order_id,
            customer_id=args.customer_id,
            plan=args.plan,
            seats=args.seats,
            email=args.email,
            amount_due=args.amount_due,
            currency=args.currency,
            expires_at=args.expires_at,
            features=args.features,
            payment_ref=args.payment_ref,
            notes=args.notes,
            status=args.status,
            activation_key=args.activation_key,
        ),
        args.json,
    )


def cmd_license_order_status(args: argparse.Namespace) -> None:
    _print(commercial_order_status(_paths(args), order_id=args.order_id or None, customer=args.customer or None), args.json)


def cmd_license_payment_record(args: argparse.Namespace) -> None:
    _print(
        commercial_payment_record(
            _paths(args),
            order_id=args.order_id,
            amount=args.amount,
            currency=args.currency,
            provider=args.provider,
            payment_ref=args.payment_ref,
            status=args.status,
            notes=args.notes,
            received_at=args.received_at,
        ),
        args.json,
    )


def cmd_license_order_renew(args: argparse.Namespace) -> None:
    _print(
        commercial_order_renew(
            _paths(args),
            order_id=args.order_id,
            seats=args.seats,
            expires_at=args.expires_at,
            status=args.status,
            notes=args.notes,
        ),
        args.json,
    )


def cmd_license_commercial_activate(args: argparse.Namespace) -> None:
    _print(
        commercial_activate_license(
            _paths(args),
            order_id=args.order_id,
            activation_request_source=args.activation_request,
            private_key_file=args.private_key,
            license_id=args.license_id,
            output_file=args.out,
            expires_at=args.expires_at,
            features=args.features,
        ),
        args.json,
    )


def cmd_license_online_activate(args: argparse.Namespace) -> None:
    _print(
        commercial_activate_online(
            _paths(args),
            server_url=args.server_url,
            order_id=args.order_id,
            activation_key=args.activation_key,
            customer=args.customer,
            plan=args.plan,
            timeout=args.timeout,
        ),
        args.json,
    )


def cmd_license_issuer_status(args: argparse.Namespace) -> None:
    _print(issuer_status(_paths(args), customer=args.customer), args.json)


def cmd_license_revoke(args: argparse.Namespace) -> None:
    _print(
        revoke_license(
            _paths(args),
            license_id=args.license_id,
            reason=args.reason,
            actor=args.actor,
        ),
        args.json,
    )


def cmd_license_sync_revocations(args: argparse.Namespace) -> None:
    _print(sync_revocations(_paths(args), url=args.url, timeout=args.timeout), args.json)


def cmd_license_server(args: argparse.Namespace) -> None:
    from .license_server import serve_license_server

    serve_license_server(
        _paths(args),
        private_key_file=args.private_key,
        host=args.host,
        port=args.port,
        issuer_token=args.issuer_token,
        update_manifest_file=args.update_manifest,
        quiet=args.quiet,
    )


def cmd_update_check(args: argparse.Namespace) -> None:
    _print(
        check_for_update(
            args.manifest,
            current_version=args.current_version or __version__,
            timeout=args.timeout,
        ),
        args.json,
    )


def cmd_update_download(args: argparse.Namespace) -> None:
    _print(
        download_update(
            _paths(args),
            args.manifest,
            out_dir=args.out_dir,
            current_version=args.current_version or __version__,
            timeout=args.timeout,
        ),
        args.json,
    )


def cmd_update_manifest(args: argparse.Namespace) -> None:
    _print(
        write_update_manifest(
            package_path=args.package,
            version=args.version,
            download_url=args.download_url,
            out=args.out,
            mandatory=args.mandatory,
            min_supported_version=args.min_supported_version,
            release_notes=args.release_notes,
            package_type=args.package_type,
        ),
        args.json,
    )


def cmd_neuron_graph_export(args: argparse.Namespace) -> None:
    paths = _paths(args)
    payload = export_neuron_graph(
        paths,
        project=args.project,
        limit=args.limit,
        output_path=args.out,
    )
    store = CevitaStore(paths)
    audit_id = store.write_audit(
        event="neuron_graph.export",
        action="memory.search",
        target=args.out or "",
        risk_level="L0",
        result="ok",
        reason="neuron graph exported through CLI",
        evidence=[args.out] if args.out else [],
    )
    payload["audit_id"] = audit_id
    _print(payload, args.json)


def cmd_memory_tree_export(args: argparse.Namespace) -> None:
    paths = _paths(args)
    payload = export_memory_tree(paths, output_path=args.out, limit=args.limit)
    audit_id = CevitaStore(paths).write_audit(
        event="memory_tree.export",
        action="memory.search",
        target=payload.get("output_path", ""),
        risk_level="L0",
        result="ok",
        reason="Resident memory tree exported through CLI",
        evidence=[payload.get("output_path", "")],
    )
    payload["audit_id"] = audit_id
    _print(payload, args.json)


def cmd_privacy_status(args: argparse.Namespace) -> None:
    _print(privacy_status(_paths(args)), args.json)


def cmd_resident_consent(args: argparse.Namespace) -> None:
    paths = _paths(args)
    policy = set_codex_follow_consent(paths, allowed=args.allow_codex_follow, answered_at=utc_now())
    audit_id = CevitaStore(paths).write_audit(
        event="resident.consent",
        action="permission.update",
        target=str(paths.resident_policy),
        risk_level="L1",
        result="ok",
        reason="User answered Cevita Codex follow-learning consent prompt.",
        evidence=[str(paths.resident_policy)],
    )
    _print(
        {
            "ok": True,
            "codex_follow_consent": bool(policy.get("codex_follow_consent")),
            "policy_file": str(paths.resident_policy),
            "audit_id": audit_id,
        },
        args.json,
    )


def cmd_idle_gpu_consent(args: argparse.Namespace) -> None:
    paths = _paths(args)
    policy = set_idle_gpu_learning_consent(paths, allowed=args.allow_idle_gpu, answered_at=utc_now())
    audit_id = CevitaStore(paths).write_audit(
        event="local_compute.idle_gpu_consent",
        action="permission.update",
        target=str(paths.resident_policy),
        risk_level="L2",
        result="ok",
        reason="User answered Cevita idle GPU local learning consent prompt.",
        evidence=[str(paths.resident_policy)],
    )
    privacy = privacy_status(paths)
    compute = local_compute_status(paths, policy={"local_compute": privacy.get("local_compute", {})})
    compute["report_path"] = write_local_compute_report(paths, compute)
    _print(
        {
            "ok": True,
            "idle_gpu_learning_allowed": bool(policy.get("local_compute", {}).get("gpu_idle_learning_allowed")),
            "policy_file": str(paths.resident_policy),
            "local_compute": compute,
            "audit_id": audit_id,
        },
        args.json,
    )


def cmd_resident_tick(args: argparse.Namespace) -> None:
    _print(
        resident_tick(
            _paths(args),
            roots=args.roots or [],
            write_memory=not args.no_memory,
            export_tree=not args.no_tree,
        ),
        args.json,
    )


def cmd_resident_status(args: argparse.Namespace) -> None:
    _print(resident_status(_paths(args)), args.json)


def cmd_resident_run(args: argparse.Namespace) -> None:
    resident_run(
        _paths(args),
        roots=args.roots or [],
        interval_seconds=args.interval_seconds,
        once=args.once,
    )


def cmd_vault_init(args: argparse.Namespace) -> None:
    paths = _paths(args)
    store = CevitaStore(paths)
    store.init()
    payload = init_learning_vault(paths)
    audit_id = store.write_audit(
        event="learning_vault.init",
        action="file.write",
        target=str(paths.vault),
        risk_level="L1",
        result="ok",
        reason="learning vault initialized through CLI",
        evidence=[str(paths.vault_manifest)],
    )
    payload["audit_id"] = audit_id
    _print(payload, args.json)


def cmd_vault_audit(args: argparse.Namespace) -> None:
    paths = _paths(args)
    store = CevitaStore(paths)
    store.init()
    payload = audit_learning_vault(paths)
    audit_id = store.write_audit(
        event="learning_vault.audit",
        action="system.self_check",
        target=str(paths.vault),
        risk_level="L0",
        result="ok" if payload.get("ok") else "failed",
        reason="learning vault audited through CLI",
        evidence=[str(paths.vault_manifest)],
    )
    payload["audit_id"] = audit_id
    _print(payload, args.json)


def cmd_benchmark_status(args: argparse.Namespace) -> None:
    payload = benchmark_status(_paths(args))
    _print(payload, args.json)


def cmd_benchmark_sync(args: argparse.Namespace) -> None:
    paths = _paths(args)
    store = CevitaStore(paths)
    store.init()
    payload = sync_benchmark_learning(
        paths,
        store,
        project=args.project,
        task=args.task or "",
    )
    _print(payload, args.json)


def cmd_vault_plan(args: argparse.Namespace) -> None:
    paths = _paths(args)
    store = CevitaStore(paths)
    store.init()
    payload = create_learning_plan(
        paths,
        store,
        task=args.task,
        project=args.project,
        limit=args.limit,
    )
    _print(payload, args.json)


def cmd_vault_process_queue(args: argparse.Namespace) -> None:
    paths = _paths(args)
    store = CevitaStore(paths)
    store.init()
    payload = process_learning_queue(
        paths,
        store,
        project=args.project,
        limit=args.limit,
        dry_run=args.dry_run,
    )
    _print(payload, args.json)


def cmd_vault_ingest_text(args: argparse.Namespace) -> None:
    paths = _paths(args)
    store = CevitaStore(paths)
    store.init()
    if args.text_file:
        text = Path(args.text_file).read_text(encoding="utf-8-sig", errors="replace")
    else:
        text = args.text
    if not text.strip():
        raise ValueError("--text or --text-file is required")
    payload = ingest_text(
        paths,
        store,
        title=args.title,
        text=text,
        source=args.source,
        project=args.project,
        tags=args.tags or [],
    )
    _print(payload, args.json)


def cmd_vault_fetch_url(args: argparse.Namespace) -> None:
    paths = _paths(args)
    store = CevitaStore(paths)
    store.init()
    payload = fetch_url(
        paths,
        store,
        url=args.url,
        project=args.project,
        title=args.title,
        tags=args.tags or [],
        max_bytes=args.max_bytes,
    )
    _print(payload, args.json)


def cmd_onboarding_consent(args: argparse.Namespace) -> None:
    payload = create_onboarding_consent(
        _paths(args),
        purpose=args.purpose,
        scopes=args.scope,
        expires_hours=args.expires_hours,
        max_files=args.max_files,
        max_total_bytes=args.max_total_bytes,
    )
    _print(payload, args.json)


def cmd_onboarding_import(args: argparse.Namespace) -> None:
    payload = import_onboarding_history(
        _paths(args),
        roots=args.roots,
        consent_token=args.consent_token,
        project=args.project,
        max_files=args.max_files,
        max_bytes_per_file=args.max_bytes_per_file,
        max_total_bytes=args.max_total_bytes,
        dry_run=args.dry_run,
    )
    _print(payload, args.json)


def cmd_asset_scan(args: argparse.Namespace) -> None:
    paths = _paths(args)
    store = CevitaStore(paths)
    store.init()
    payload = scan_software_assets(paths, store=store, write_memory=not args.no_memory)
    _print(payload, args.json)


def cmd_asset_search(args: argparse.Namespace) -> None:
    paths = _paths(args)
    store = CevitaStore(paths)
    store.init()
    payload = search_software_assets(
        paths,
        query=getattr(args, "query", "") or "",
        category=args.category,
        limit=args.limit,
    )
    audit_id = store.write_audit(
        event="software_assets.search",
        action="memory.search",
        target=(getattr(args, "query", "") or args.category or "all"),
        risk_level="L0",
        result="ok",
        reason="software asset memory searched through CLI",
        evidence=[item["id"] for item in payload["results"]],
    )
    payload["audit_id"] = audit_id
    _print(payload, args.json)


def cmd_asset_add(args: argparse.Namespace) -> None:
    paths = _paths(args)
    store = CevitaStore(paths)
    store.init()
    payload = register_software_asset(
        paths,
        store,
        name=args.name,
        category=args.category,
        executable_path=args.path or "",
        aliases=args.aliases or [],
        tags=args.tags or [],
        version=args.version or "",
        notes=args.notes or "",
        source=args.source,
    )
    _print(payload, args.json)


def cmd_quality_gate(args: argparse.Namespace) -> None:
    payload = audit_deliverables(
        _paths(args),
        args.paths,
        project=args.project,
        required_terms=args.required_terms or [],
        strict=bool(args.strict),
        write_report=not args.no_report,
    )
    if args.strict and payload.get("ok") is not True:
        _print(payload, args.json)
        raise SystemExit(2)
    _print(payload, args.json)


def cmd_system_diagnostics(args: argparse.Namespace) -> None:
    payload = audit_system_noise(
        _paths(args),
        write_report=not args.no_report,
    )
    _print(payload, args.json)


def cmd_serve(args: argparse.Namespace) -> None:
    from .daemon import serve

    serve(
        _paths(args),
        host=args.host,
        port=args.port,
        project_root=args.project_root,
        quiet=args.quiet,
        resident=args.resident,
        resident_interval_seconds=args.resident_interval_seconds,
    )


def cmd_cleanup_audit(args: argparse.Namespace) -> None:
    payload = audit_cleanup(
        _paths(args),
        project_root=args.project_root,
        archive_root=args.archive_root,
        min_age_days=args.min_age_days,
        include_system_temp=args.include_system_temp,
        include_heavy_dev=args.include_heavy_dev,
        include_c_drive_steward=not args.no_c_drive_steward,
        min_c_drive_free_gb=args.min_c_drive_free_gb,
        write_report=not args.no_report,
    )
    _print(payload, args.json)


def cmd_cleanup_run(args: argparse.Namespace) -> None:
    payload = run_cleanup(
        _paths(args),
        project_root=args.project_root,
        archive_root=args.archive_root,
        min_age_days=args.min_age_days,
        include_system_temp=args.include_system_temp,
        include_heavy_dev=args.include_heavy_dev,
        include_c_drive_steward=not args.no_c_drive_steward,
        min_c_drive_free_gb=args.min_c_drive_free_gb,
        execute=args.execute,
        move_generated=args.move_generated,
    )
    _print(payload, args.json)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cevita", description="Cevita local capability evolution core")
    parser.add_argument("--home", help="Cevita home folder; defaults to %%USERPROFILE%%\\Documents\\Cevita")
    parser.add_argument("--json", action="store_true", help="print JSON where applicable")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="initialize local Cevita home")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("memory-add", help="add structured memory")
    p.add_argument("--type", default="lesson", choices=["lesson", "correction", "fact", "decision", "note"])
    p.add_argument("--project", default="global")
    p.add_argument("--text", required=True)
    p.add_argument("--source", default="manual")
    p.add_argument("--confidence", type=float, default=0.8)
    p.set_defaults(func=cmd_memory_add)

    p = sub.add_parser("memory-search", help="search local memory")
    p.add_argument("--query", required=True)
    p.add_argument("--project")
    p.add_argument("--type", choices=["lesson", "correction", "fact", "decision", "note"])
    p.add_argument("--limit", type=int, default=10)
    p.set_defaults(func=cmd_memory_search)

    p = sub.add_parser("startup", help="generate startup context pack")
    p.add_argument("--project")
    p.add_argument("--task", default="")
    p.add_argument("--cwd")
    p.add_argument("--out")
    p.set_defaults(func=cmd_startup)

    p = sub.add_parser("permission-preflight", help="explain local permission state before execution")
    p.add_argument("--actions", nargs="+", required=True)
    p.add_argument("--paths", nargs="*", default=[])
    p.set_defaults(func=cmd_permission_preflight)

    p = sub.add_parser("permission-request", help="create an auditable user-decision permission request")
    p.add_argument("--actions", nargs="+", required=True)
    p.add_argument("--paths", nargs="*", default=[])
    p.add_argument("--purpose", default="")
    p.add_argument("--requester", default="cevita")
    p.add_argument("--minutes", type=int, default=30)
    p.add_argument("--prompt", action="store_true", help="try to show a local approve/deny prompt immediately")
    p.add_argument("--no-gui", action="store_true", help="skip GUI prompt and return CLI/MCP fallback instructions")
    p.add_argument("--approve-minutes", type=int, default=60)
    p.set_defaults(func=cmd_permission_request)

    p = sub.add_parser("permission-request-status", help="list permission requests or inspect one request")
    p.add_argument("--request-id", default="")
    p.set_defaults(func=cmd_permission_request_status)

    p = sub.add_parser("permission-approve", help="approve a pending Cevita permission request")
    p.add_argument("--request-id", required=True)
    p.add_argument("--password", default="", help="optional Cevita owner password for L2/L3/L4 requests")
    p.add_argument("--minutes", type=int, default=60)
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_permission_approve)

    p = sub.add_parser("permission-deny", help="deny a pending Cevita permission request")
    p.add_argument("--request-id", required=True)
    p.add_argument("--reason", default="")
    p.set_defaults(func=cmd_permission_deny)

    p = sub.add_parser("permission-prompt", help="try to show the local Cevita permission prompt for a request")
    p.add_argument("--request-id", required=True)
    p.add_argument("--password", default="", help="optional Cevita owner password for L2/L3/L4 requests")
    p.add_argument("--minutes", type=int, default=60)
    p.add_argument("--no-gui", action="store_true")
    p.set_defaults(func=cmd_permission_prompt)

    p = sub.add_parser("normalize-text", help="normalize likely Chairman speech-to-text aliases only in Cevita context")
    p.add_argument("--text", required=True)
    p.add_argument("--force-cevita-context", action="store_true")
    p.set_defaults(func=cmd_normalize_text)

    p = sub.add_parser("auth-init", help="initialize Cevita owner password")
    p.add_argument("--password", required=True, help="Cevita owner password; for production use an interactive prompt wrapper")
    p.add_argument("--force", action="store_true", help="overwrite existing owner password")
    p.set_defaults(func=cmd_auth_init)

    p = sub.add_parser("auth-unlock", help="unlock a temporary Cevita owner session")
    p.add_argument("--password", required=True)
    p.add_argument("--minutes", type=int, default=60)
    p.set_defaults(func=cmd_auth_unlock)

    p = sub.add_parser("auth-revoke", help="revoke active Cevita owner session")
    p.set_defaults(func=cmd_auth_revoke)

    p = sub.add_parser("capability-grant", help="grant Cevita capability for a scope")
    p.add_argument("--capability", required=True)
    p.add_argument("--scope", required=True)
    p.add_argument("--risk", default="L1", choices=["L0", "L1", "L2", "L3"])
    p.add_argument("--minutes", type=int)
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_capability_grant)

    p = sub.add_parser("capability-list", help="list Cevita capability grants")
    p.set_defaults(func=cmd_capability_list)

    p = sub.add_parser("capability-revoke", help="revoke a Cevita capability grant")
    p.add_argument("--grant-id", required=True)
    p.set_defaults(func=cmd_capability_revoke)

    p = sub.add_parser("self-check", help="run Cevita self-diagnostics and write a report")
    p.add_argument("--project-root", help="optional repository/project root to check plugin and visualizer files")
    p.add_argument("--no-report", action="store_true", help="do not write reports/self_check_latest.*")
    p.set_defaults(func=cmd_self_check)

    p = sub.add_parser("delivery-protocol", help="audit the Cevita delivery evidence protocol and write evidence")
    p.add_argument("--task", default="", help="current task or deliverable being checked")
    p.add_argument("--project-root", help="optional repository/project root for this delivery")
    p.add_argument("--no-report", action="store_true", help="do not write reports/delivery_protocol/latest files")
    p.set_defaults(func=cmd_delivery_protocol)

    p = sub.add_parser("self-evolution-status", help="audit Cevita self-evolution/self-purification loop and write evidence")
    p.add_argument("--no-report", action="store_true", help="do not write reports/self_evolution/self_evolution_latest.json")
    p.set_defaults(func=cmd_self_evolution)

    p = sub.add_parser("life-status", help="audit Cevita Life Kernel: identity, health score, emotion-like state, survival pressure and safety boundary")
    p.add_argument("--event", default="manual-audit")
    p.add_argument("--outcome", default="ok")
    p.add_argument("--task", default="")
    p.add_argument("--no-report", action="store_true", help="do not write reports/life_kernel/life_kernel_latest.json")
    p.set_defaults(func=cmd_life_status)

    p = sub.add_parser("life-tick", help="advance Cevita Life Kernel after a task, failure, correction or self-repair cycle")
    p.add_argument("--event", required=True)
    p.add_argument("--outcome", default="ok")
    p.add_argument("--task", default="")
    p.add_argument("--no-report", action="store_true")
    p.add_argument("--no-memory", action="store_true", help="do not add a life-kernel tick memory")
    p.set_defaults(func=cmd_life_tick)

    p = sub.add_parser("evolution-cycle", help="run one bounded Cevita self-evolution cycle and write an evolution backlog")
    p.add_argument("--project", default="cevita")
    p.add_argument("--execute", action="store_true", help="execute only safe local steps such as processing approved learning queue items")
    p.add_argument("--learning-limit", type=int, default=3)
    p.add_argument("--no-report", action="store_true")
    p.set_defaults(func=cmd_evolution_cycle)

    p = sub.add_parser("mini-model-status", help="show the local Cevita mini model state, rules and truth boundary")
    p.add_argument("--no-refresh", action="store_true", help="do not build the model if it is missing")
    p.set_defaults(func=cmd_mini_model_status)

    p = sub.add_parser("mini-model-update", help="update the local Cevita mini model from memory, corrections, quality gates and reports")
    p.add_argument("--project", default="cevita")
    p.add_argument("--project-root")
    p.add_argument("--reason", default="manual")
    p.add_argument("--no-report", action="store_true")
    p.add_argument("--no-memory", action="store_true", help="do not add a memory record for this model update")
    p.set_defaults(func=cmd_mini_model_update)

    p = sub.add_parser("task-self-check", help="classify a task against Cevita mini-model rules before an agent starts work")
    p.add_argument("--task", required=True)
    p.add_argument("--project", default="global")
    p.add_argument("--limit", type=int, default=8)
    p.set_defaults(func=cmd_task_self_check)

    p = sub.add_parser("idle-evolution-cycle", help="run a bounded local idle evolution cycle: model update, safe learning queue, tree export and cleanup audit")
    p.add_argument("--project", default="cevita")
    p.add_argument("--project-root")
    p.add_argument("--roots", nargs="*", default=[])
    p.add_argument("--execute", action="store_true", help="execute only approved/safe local evolution steps")
    p.add_argument("--force", action="store_true", help="run even if the mini model was updated recently")
    p.add_argument("--learning-limit", type=int, default=2)
    p.add_argument("--no-report", action="store_true")
    p.set_defaults(func=cmd_idle_evolution_cycle)

    p = sub.add_parser("local-compute-status", help="show CPU resident and optional idle GPU local learning status")
    p.add_argument("--write-report", action="store_true", help="write reports/local_compute/local_compute_latest.json")
    p.set_defaults(func=cmd_local_compute_status)

    p = sub.add_parser("problem-loop-status", help="audit Cevita's discover-remember-correct problem loop")
    p.add_argument("--project", default="cevita")
    p.add_argument("--no-report", action="store_true")
    p.set_defaults(func=cmd_problem_loop_status)

    p = sub.add_parser("problem-record", help="record a discovered problem into Cevita's problem loop ledger")
    p.add_argument("--project", default="cevita")
    p.add_argument("--title", required=True)
    p.add_argument("--detail", required=True)
    p.add_argument("--source", default="manual")
    p.add_argument("--severity", default="medium")
    p.add_argument("--evidence", nargs="*", default=[])
    p.add_argument("--expected-rule", default="")
    p.set_defaults(func=cmd_problem_record)

    p = sub.add_parser("problem-promote", help="promote a recorded problem into correction memory, lesson and rule")
    p.add_argument("--project", default="cevita")
    p.add_argument("--problem-id", required=True)
    p.add_argument("--correction", required=True)
    p.add_argument("--rule", required=True)
    p.add_argument("--gate", default="")
    p.set_defaults(func=cmd_problem_promote)

    p = sub.add_parser("problem-verify", help="verify whether a recorded problem has stopped recurring")
    p.add_argument("--problem-id", required=True)
    p.add_argument("--passed", action="store_true")
    p.add_argument("--method", required=True)
    p.add_argument("--evidence", nargs="*", default=[])
    p.add_argument("--notes", default="")
    p.set_defaults(func=cmd_problem_verify)

    p = sub.add_parser("license-fingerprint", help="show current machine fingerprint for Cevita licensing")
    p.set_defaults(func=cmd_license_fingerprint)

    p = sub.add_parser("license-status", help="show Cevita license status for this computer")
    p.set_defaults(func=cmd_license_status)

    p = sub.add_parser("license-policy", help="show or write persistent Cevita license enforcement policy")
    p.add_argument("--write", action="store_true", help="write permissions/license_policy.json")
    p.add_argument("--require-license", action="store_true", help="persist hard-blocking license enforcement")
    p.add_argument("--edition", default="tester", choices=["tester", "commercial", "owner-dev"], help="release edition written to policy")
    p.add_argument("--activation-customer", default="", help="customer/tester name written to policy")
    p.add_argument("--source", default="cli", help="policy source, such as installer, commercial-installer or cli")
    p.add_argument("--reason", default="", help="why this policy was written")
    p.set_defaults(func=cmd_license_policy)

    p = sub.add_parser("license-request", help="write a Cevita activation request for this computer")
    p.add_argument("--customer", default="")
    p.add_argument("--plan", default="tester")
    p.add_argument("--no-write", action="store_true", help="print activation request but do not write permissions/activation_request.json")
    p.set_defaults(func=cmd_license_request)

    p = sub.add_parser("license-enforce", help="enforce Cevita license policy and exit nonzero when blocked")
    p.add_argument("--required", action="store_true", help="require a valid machine-bound license")
    p.set_defaults(func=cmd_license_enforce)

    p = sub.add_parser("license-issue", help="issue a machine-bound Cevita license with an offline private key")
    p.add_argument("--customer", required=True)
    p.add_argument("--license-id", required=True)
    p.add_argument("--plan", default="tester")
    p.add_argument("--expires-at")
    p.add_argument("--features", nargs="*", default=["core", "memory", "quality-gate", "learning-vault"])
    p.add_argument("--max-machines", type=int, default=1)
    p.add_argument("--seat-scope", help="optional issuer ledger seat scope, such as a commercial order id")
    p.add_argument("--private-key", help="offline issuer private key JSON; never ship this file in tester packages")
    p.add_argument("--activation-request", help="tester activation_request.json path or JSON text; binds license to that machine instead of the issuer computer")
    p.add_argument("--out", help="write issued license JSON to this path, for sending back to the tester")
    p.add_argument("--dev-insecure", action="store_true", help="issue an insecure HMAC dev license for local smoke tests only")
    p.add_argument("--no-write", action="store_true", help="print license but do not write permissions/license.json")
    p.set_defaults(func=cmd_license_issue)

    p = sub.add_parser("license-install", help="install and validate a Cevita license JSON file or JSON text")
    p.add_argument("--source", required=True)
    p.set_defaults(func=cmd_license_install)

    p = sub.add_parser("license-customer-upsert", help="create or update a Cevita commercial customer record")
    p.add_argument("--customer-id", default="")
    p.add_argument("--name", default="")
    p.add_argument("--email", default="")
    p.add_argument("--company", default="")
    p.add_argument("--phone", default="")
    p.add_argument("--status", default="active", choices=["active", "suspended", "blocked"])
    p.add_argument("--notes", default="")
    p.set_defaults(func=cmd_license_customer_upsert)

    p = sub.add_parser("license-customer-status", help="show Cevita commercial customer records")
    p.add_argument("--customer-id", default="")
    p.add_argument("--email", default="")
    p.set_defaults(func=cmd_license_customer_status)

    p = sub.add_parser("license-order-create", help="create a Cevita commercial order with a seat limit")
    p.add_argument("--customer", required=True)
    p.add_argument("--order-id", default="")
    p.add_argument("--customer-id", default="")
    p.add_argument("--plan", default="commercial")
    p.add_argument("--seats", type=int, default=1)
    p.add_argument("--email", default="")
    p.add_argument("--amount-due", type=float, default=0.0)
    p.add_argument("--currency", default="USD")
    p.add_argument("--expires-at")
    p.add_argument("--features", nargs="*", default=["core", "memory", "quality-gate", "learning-vault", "life-kernel", "mcp"])
    p.add_argument("--payment-ref", default="")
    p.add_argument("--notes", default="")
    p.add_argument("--status", default="active", choices=["active", "suspended", "cancelled"])
    p.add_argument("--activation-key", default="", help="optional customer activation key; generated when omitted")
    p.set_defaults(func=cmd_license_order_create)

    p = sub.add_parser("license-order-status", help="show Cevita commercial orders, seats and activated machines")
    p.add_argument("--order-id", default="")
    p.add_argument("--customer", default="")
    p.set_defaults(func=cmd_license_order_status)

    p = sub.add_parser("license-payment-record", help="record a Cevita commercial payment against an order")
    p.add_argument("--order-id", required=True)
    p.add_argument("--amount", type=float, required=True)
    p.add_argument("--currency", default="USD")
    p.add_argument("--provider", default="manual")
    p.add_argument("--payment-ref", default="")
    p.add_argument("--status", default="paid", choices=["paid", "pending", "failed", "refunded"])
    p.add_argument("--notes", default="")
    p.add_argument("--received-at")
    p.set_defaults(func=cmd_license_payment_record)

    p = sub.add_parser("license-order-renew", help="renew or update a Cevita commercial order")
    p.add_argument("--order-id", required=True)
    p.add_argument("--seats", type=int)
    p.add_argument("--expires-at")
    p.add_argument("--status", default="active", choices=["active", "suspended", "cancelled"])
    p.add_argument("--notes", default="")
    p.set_defaults(func=cmd_license_order_renew)

    p = sub.add_parser("license-commercial-activate", help="issue a machine-bound license against a commercial order seat")
    p.add_argument("--order-id", required=True)
    p.add_argument("--activation-request", required=True, help="tester activation_request.json path or JSON text")
    p.add_argument("--license-id", default="")
    p.add_argument("--private-key", help="offline issuer private key JSON; never ship this file in tester packages")
    p.add_argument("--out", help="write issued license JSON to this path")
    p.add_argument("--expires-at")
    p.add_argument("--features", nargs="*")
    p.set_defaults(func=cmd_license_commercial_activate)

    p = sub.add_parser("license-online-activate", help="activate this computer online with a Cevita order id and customer activation key")
    p.add_argument("--server-url", required=True, help="activation server base URL, for example https://example.com")
    p.add_argument("--order-id", required=True)
    p.add_argument("--activation-key", required=True)
    p.add_argument("--customer", default="")
    p.add_argument("--plan", default="commercial")
    p.add_argument("--timeout", type=float, default=20.0)
    p.set_defaults(func=cmd_license_online_activate)

    p = sub.add_parser("license-issuer-status", help="show issuer activation ledger, seats and revoked licenses")
    p.add_argument("--customer", help="optional customer/tester filter")
    p.set_defaults(func=cmd_license_issuer_status)

    p = sub.add_parser("license-revoke", help="revoke a Cevita license id in the local revocation list and issuer ledger")
    p.add_argument("--license-id", required=True)
    p.add_argument("--reason", default="")
    p.add_argument("--actor", default="issuer")
    p.set_defaults(func=cmd_license_revoke)

    p = sub.add_parser("license-sync-revocations", help="download and install Cevita license revocation state from an activation server")
    p.add_argument("--url", required=True, help="revocation endpoint URL, for example http://127.0.0.1:8788/revocations")
    p.add_argument("--timeout", type=float, default=10.0)
    p.set_defaults(func=cmd_license_sync_revocations)

    p = sub.add_parser("license-server", help="run a local Cevita activation server for issuer-side testing")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8788)
    p.add_argument("--private-key", required=True, help="offline issuer private key JSON; never ship it in tester packages")
    p.add_argument("--issuer-token", required=True, help="required token sent in X-Cevita-Issuer-Token for issuer management")
    p.add_argument("--update-manifest", default="", help="optional update manifest JSON served at /updates/latest")
    p.add_argument("--quiet", action="store_true")
    p.set_defaults(func=cmd_license_server)

    p = sub.add_parser("update-check", help="check a Cevita update manifest and report whether a newer package is available")
    p.add_argument("--manifest", required=True, help="manifest URL, JSON file path or JSON text")
    p.add_argument("--current-version", default=__version__)
    p.add_argument("--timeout", type=float, default=10.0)
    p.set_defaults(func=cmd_update_check)

    p = sub.add_parser("update-download", help="download a newer Cevita update package and verify its size and sha256")
    p.add_argument("--manifest", required=True, help="manifest URL, JSON file path or JSON text")
    p.add_argument("--out-dir", default="", help="download folder; defaults to D:/Temp/Cevita/updates when available")
    p.add_argument("--current-version", default=__version__)
    p.add_argument("--timeout", type=float, default=30.0)
    p.set_defaults(func=cmd_update_download)

    p = sub.add_parser("update-manifest", help="write a hash-verified Cevita update manifest for a release package")
    p.add_argument("--package", required=True, help="release package path")
    p.add_argument("--version", required=True, help="latest version advertised to clients")
    p.add_argument("--download-url", required=True, help="public or local URL clients will download")
    p.add_argument("--out", required=True, help="manifest JSON output path")
    p.add_argument("--mandatory", action="store_true")
    p.add_argument("--min-supported-version", default="")
    p.add_argument("--release-notes", default="")
    p.add_argument("--package-type", default="zip")
    p.set_defaults(func=cmd_update_manifest)

    p = sub.add_parser("neuron-graph-export", help="export recent memory as a Cevita visualizer neuron graph")
    p.add_argument("--project")
    p.add_argument("--limit", type=int, default=40)
    p.add_argument("--out", required=True, help="output JSON path")
    p.set_defaults(func=cmd_neuron_graph_export)

    p = sub.add_parser("memory-tree-export", help="export the Cevita resident memory tree: roots, trunks, branches and leaves")
    p.add_argument("--limit", type=int, default=240)
    p.add_argument("--out", help="output JSON path; defaults to runtime index/memory_tree.json")
    p.set_defaults(func=cmd_memory_tree_export)

    p = sub.add_parser("privacy-status", help="show Cevita Resident privacy boundary and default-deny categories")
    p.set_defaults(func=cmd_privacy_status)

    p = sub.add_parser("resident-consent", help="record user consent for Cevita Resident to follow Codex task metadata")
    consent = p.add_mutually_exclusive_group(required=True)
    consent.add_argument("--allow-codex-follow", action="store_true")
    consent.add_argument("--deny-codex-follow", action="store_false", dest="allow_codex_follow")
    p.set_defaults(func=cmd_resident_consent)

    p = sub.add_parser("idle-gpu-consent", help="record owner consent for optional idle GPU local learning")
    gpu_consent = p.add_mutually_exclusive_group(required=True)
    gpu_consent.add_argument("--allow-idle-gpu", action="store_true")
    gpu_consent.add_argument("--deny-idle-gpu", action="store_false", dest="allow_idle_gpu")
    p.set_defaults(func=cmd_idle_gpu_consent)

    p = sub.add_parser("resident-tick", help="run one privacy-safe Cevita Resident metadata tick and update memory tree")
    p.add_argument("--roots", nargs="*", default=[])
    p.add_argument("--no-memory", action="store_true")
    p.add_argument("--no-tree", action="store_true")
    p.set_defaults(func=cmd_resident_tick)

    p = sub.add_parser("resident-status", help="show Cevita Resident state, privacy policy and memory tree location")
    p.set_defaults(func=cmd_resident_status)

    p = sub.add_parser("resident-run", help="run Cevita Resident loop locally; metadata only by default")
    p.add_argument("--roots", nargs="*", default=[])
    p.add_argument("--interval-seconds", type=int, default=900)
    p.add_argument("--once", action="store_true")
    p.set_defaults(func=cmd_resident_run)

    p = sub.add_parser("vault-init", help="initialize Cevita's local learning vault")
    p.set_defaults(func=cmd_vault_init)

    p = sub.add_parser("vault-audit", help="audit Cevita's local learning vault")
    p.set_defaults(func=cmd_vault_audit)

    p = sub.add_parser("benchmark-status", help="show Cevita's official competitor benchmark sources and learning-vault state")
    p.set_defaults(func=cmd_benchmark_status)

    p = sub.add_parser("benchmark-sync", help="ingest official competitor lessons and queue a Cevita evolution plan")
    p.add_argument("--project", default="cevita")
    p.add_argument("--task", default="")
    p.set_defaults(func=cmd_benchmark_sync)

    p = sub.add_parser("vault-plan", help="create and queue a Cevita learning plan for a task")
    p.add_argument("--project", default="global")
    p.add_argument("--task", required=True)
    p.add_argument("--limit", type=int, default=8)
    p.set_defaults(func=cmd_vault_plan)

    p = sub.add_parser("vault-process-queue", help="process queued Cevita learning tasks into local notes and knowledge index")
    p.add_argument("--project")
    p.add_argument("--limit", type=int, default=5)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_vault_process_queue)

    p = sub.add_parser("vault-ingest-text", help="ingest trusted text into Cevita's learning vault")
    p.add_argument("--project", default="global")
    p.add_argument("--title", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--text", default="")
    p.add_argument("--text-file")
    p.add_argument("--tags", nargs="*", default=[])
    p.set_defaults(func=cmd_vault_ingest_text)

    p = sub.add_parser("vault-fetch-url", help="fetch a size-limited public URL into Cevita's learning vault")
    p.add_argument("--project", default="global")
    p.add_argument("--url", required=True)
    p.add_argument("--title")
    p.add_argument("--tags", nargs="*", default=[])
    p.add_argument("--max-bytes", type=int, default=2_000_000)
    p.set_defaults(func=cmd_vault_fetch_url)

    p = sub.add_parser("onboarding-consent", help="create explicit consent before Cevita reads local user history")
    p.add_argument("--purpose", default="Build a local user habit and work-context profile for Cevita.")
    p.add_argument("--scope", nargs="*", default=["history_import"])
    p.add_argument("--expires-hours", type=int, default=24)
    p.add_argument("--max-files", type=int, default=200)
    p.add_argument("--max-total-bytes", type=int, default=5_000_000)
    p.set_defaults(func=cmd_onboarding_consent)

    p = sub.add_parser("onboarding-import", help="import explicit local text roots into a Cevita user profile after consent")
    p.add_argument("--roots", nargs="+", required=True)
    p.add_argument("--consent-token")
    p.add_argument("--project", default="user-profile")
    p.add_argument("--max-files", type=int, default=200)
    p.add_argument("--max-bytes-per-file", type=int, default=120_000)
    p.add_argument("--max-total-bytes", type=int, default=5_000_000)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_onboarding_import)

    p = sub.add_parser("asset-scan", help="scan and update Cevita's local software asset memory")
    p.add_argument("--no-memory", action="store_true", help="do not add a summary fact memory for this scan")
    p.set_defaults(func=cmd_asset_scan)

    p = sub.add_parser("asset-search", help="search Cevita's local software asset memory")
    p.add_argument("--query", default="")
    p.add_argument("--category")
    p.add_argument("--limit", type=int, default=10)
    p.set_defaults(func=cmd_asset_search)

    p = sub.add_parser("asset-list", help="list Cevita's local software asset memory")
    p.add_argument("--category")
    p.add_argument("--limit", type=int, default=50)
    p.set_defaults(func=cmd_asset_search)

    p = sub.add_parser("asset-add", help="manually register a local software asset")
    p.add_argument("--name", required=True)
    p.add_argument("--category", default="tool")
    p.add_argument("--path", default="")
    p.add_argument("--aliases", nargs="*", default=[])
    p.add_argument("--tags", nargs="*", default=[])
    p.add_argument("--version", default="")
    p.add_argument("--notes", default="")
    p.add_argument("--source", default="manual")
    p.set_defaults(func=cmd_asset_add)

    p = sub.add_parser("quality-gate", help="audit files before delivery and write quality-gate evidence")
    p.add_argument("--project", default="global")
    p.add_argument("--paths", nargs="+", required=True)
    p.add_argument("--required-terms", nargs="*", default=[])
    p.add_argument("--strict", action="store_true", help="hard-fail if any non-warning check fails")
    p.add_argument("--no-report", action="store_true")
    p.set_defaults(func=cmd_quality_gate)

    p = sub.add_parser("system-diagnostics", help="audit scheduled tasks/startup entries that may cause pop-up command windows")
    p.add_argument("--no-report", action="store_true")
    p.set_defaults(func=cmd_system_diagnostics)

    p = sub.add_parser("serve", help="run the local Cevita HTTP daemon on localhost")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--project-root")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--resident", action="store_true", help="also run a privacy-safe resident metadata loop")
    p.add_argument("--resident-interval-seconds", type=int, default=900)
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("cleanup-audit", help="audit C-drive/generated caches and write cleanup report")
    p.add_argument("--project-root")
    p.add_argument("--archive-root")
    p.add_argument("--min-age-days", type=float, default=0)
    p.add_argument("--include-system-temp", action="store_true")
    p.add_argument("--include-heavy-dev", action="store_true")
    p.add_argument("--no-c-drive-steward", action="store_true", help="disable full C-drive high-risk root audit")
    p.add_argument("--min-c-drive-free-gb", type=float, default=20.0)
    p.add_argument("--no-report", action="store_true")
    p.set_defaults(func=cmd_cleanup_audit)

    p = sub.add_parser("cleanup-run", help="dry-run or execute Cevita cleanup plan")
    p.add_argument("--project-root")
    p.add_argument("--archive-root")
    p.add_argument("--min-age-days", type=float, default=0)
    p.add_argument("--include-system-temp", action="store_true")
    p.add_argument("--include-heavy-dev", action="store_true")
    p.add_argument("--no-c-drive-steward", action="store_true", help="disable full C-drive high-risk root audit")
    p.add_argument("--min-c-drive-free-gb", type=float, default=20.0)
    p.add_argument("--execute", action="store_true", help="actually delete/move eligible candidates; default is dry-run")
    p.add_argument("--move-generated", action="store_true", help="move generated-artifact candidates to archive root")
    p.set_defaults(func=cmd_cleanup_run)

    p = sub.add_parser("learn-correction", help="convert Chairman correction into memory + lesson")
    p.add_argument("--project", default="global")
    p.add_argument("--problem", required=True)
    p.add_argument("--correction", required=True)
    p.add_argument("--rule", required=True)
    p.add_argument("--source", default="chairman-correction")
    p.set_defaults(func=cmd_learn_correction)

    p = sub.add_parser("version", help="print version")
    p.set_defaults(func=lambda args: _print({"version": __version__}, args.json))
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    command = str(getattr(args, "command", "") or "")
    if command not in LICENSE_GATE_EXEMPT_COMMANDS and not command.startswith("license-"):
        gate = enforce_license(_paths(args))
        if gate.get("blocked"):
            _print({**gate, "command": command, "global_license_gate": True}, args.json)
            raise SystemExit(2)
    args.func(args)


if __name__ == "__main__":
    main()


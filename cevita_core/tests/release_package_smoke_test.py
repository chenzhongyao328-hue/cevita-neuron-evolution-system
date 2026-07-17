from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


REQUIRED_PERMISSION_ACTIONS = {
    "install.run",
    "installer.fix",
    "package.inspect",
    "package.write",
    "archive.write",
    "test.run",
    "permission.update",
}

REQUIRED_PACKAGE_ENTRIES = {
    "LICENSE",
    "NOTICE",
    ".agents/plugins/marketplace.json",
    "INSTALL_FOR_TESTERS.md",
    "START_HERE.ps1",
    "START_HERE.sh",
    "install.py",
    "install_for_testers.ps1",
    "install_for_testers.sh",
    "RELEASE_NOTES_0.3.25.md",
    "RELEASE_NOTES_GITHUB_PUBLIC_R1_20260717.md",
    "scripts/build_cevita_tester_package.py",
    "scripts/check_cevita_public_naming.py",
    "cevita_core/pyproject.toml",
    "cevita_core/cevita/__init__.py",
    "cevita_core/cevita/cli.py",
    "cevita_core/cevita/delivery_protocol.py",
    "cevita_core/cevita/license_server.py",
    "cevita_core/cevita/mcp_server.py",
    "cevita_core/cevita/update.py",
    "cevita_core/cevita/life_kernel.py",
    "cevita_core/cevita/quality_gate.py",
    "cevita_core/cevita/permissions.py",
    "cevita_core/tests/smoke_test.py",
    "cevita_core/tests/chairman_file_style_quality_gate_test.py",
    "cevita_core/tests/update_and_activation_flow_test.py",
    "cevita_core/tests/mcp_smoke_test.py",
    "cevita_core/tests/delivery_protocol_smoke_test.py",
    "cevita_core/tests/release_package_smoke_test.py",
    "cevita_core/tests/run_all_tests.py",
    "plugins/cevita/.codex-plugin/plugin.json",
    "plugins/cevita/.mcp.json",
    "plugins/cevita/scripts/install_cevita.ps1",
    "plugins/cevita/scripts/upgrade_cleanup.ps1",
    "plugins/cevita/scripts/collect_cevita_diagnostics.ps1",
    "plugins/cevita/scripts/uninstall_cevita_tester.ps1",
    "plugins/cevita/skills/cevita-startup/SKILL.md",
    "plugins/cevita/skills/cevita-orchestrator/SKILL.md",
}

FORBIDDEN_ZIP_PARTS = {
    ".git/",
    "node_modules/",
    "__pycache__/",
    ".pytest_cache/",
    "cevita_runtime/",
    "cevita_runtime_test/",
    "issuer_private_key",
    "private_key.json",
    "license_private",
}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def has_core(path: Path) -> bool:
    return (path / "pyproject.toml").exists() and (path / "cevita" / "__init__.py").exists()


def normalize_project_root(path: Path) -> Path:
    path = path.resolve()
    if (path / "core" / "pyproject.toml").exists() or (path / "cevita_core" / "pyproject.toml").exists():
        return path
    if has_core(path) and (path.parent / "scripts" / "build_cevita_tester_package.py").exists():
        return path.parent
    return path


def resolve_core_root(project_root: Path) -> Path:
    for candidate in (project_root / "cevita_core", project_root / "core", project_root):
        candidate = candidate.resolve()
        if has_core(candidate):
            return candidate
    raise AssertionError(f"Cevita core source not found under {project_root}")


def personal_marketplace_root() -> Path:
    profile = os.environ.get("USERPROFILE")
    if profile:
        return Path(profile) / "cevita_marketplace"
    return Path.home() / "cevita_marketplace"


def resolve_plugin_root(project_root: Path) -> Path:
    for candidate in (
        project_root / "plugins" / "cevita",
        personal_marketplace_root() / "plugins" / "cevita",
    ):
        candidate = candidate.resolve()
        if (candidate / ".codex-plugin" / "plugin.json").exists():
            return candidate
    raise AssertionError(f"Cevita plugin source not found for {project_root}")


def extract_init_version(core_root: Path) -> str:
    init_path = core_root / "cevita" / "__init__.py"
    tree = ast.parse(read(init_path))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__version__":
                    if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                        return node.value.value
    raise AssertionError("__version__ not found")


def extract_pyproject_version(core_root: Path) -> str:
    pyproject = read(core_root / "pyproject.toml")
    match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.MULTILINE)
    if not match:
        raise AssertionError("pyproject version not found")
    return match.group(1)


def version_tuple(value: str) -> tuple[int, ...]:
    return tuple(int(part) for part in value.split(".") if part.isdigit())


def assert_contains(path: Path, text: str, label: str, errors: list[str]) -> None:
    if text not in read(path):
        errors.append(f"{label}: missing {text!r} in {path}")


def assert_not_contains(path: Path, text: str, label: str, errors: list[str]) -> None:
    if text in read(path):
        errors.append(f"{label}: stale {text!r} remains in {path}")


def validate_zip(zip_path: Path) -> tuple[list[str], list[str]]:
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())
    missing = sorted(REQUIRED_PACKAGE_ENTRIES - names)
    forbidden = sorted(
        name
        for name in names
        if any(part.lower() in name.lower() for part in FORBIDDEN_ZIP_PARTS)
        or Path(name).suffix.lower() in {".pyc", ".pyo", ".db", ".sqlite", ".sqlite3", ".zip", ".7z", ".rar"}
    )
    return missing, forbidden


def run_package_builder(project_root: Path, errors: list[str]) -> dict[str, object]:
    builder = project_root / "scripts" / "build_cevita_tester_package.py"
    if not builder.exists():
        errors.append(f"missing package builder: {builder}")
        return {}

    tmp_root = Path(tempfile.mkdtemp(prefix="cevita_release_package_"))
    try:
        result = subprocess.run(
            [
                sys.executable,
                str(builder),
                "--root",
                str(project_root),
                "--out",
                str(tmp_root),
                "--stamp",
                "smoke",
                "--json",
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            errors.append(f"package builder failed: {result.stderr or result.stdout}")
            return {}
        payload = json.loads(result.stdout)
        zip_path = Path(payload["zip_path"])
        missing, forbidden = validate_zip(zip_path)
        if missing:
            errors.append(f"package missing entries: {missing}")
        if forbidden:
            errors.append(f"package forbidden entries: {forbidden[:20]}")
        payload["missing_entries"] = missing
        payload["forbidden_entries"] = forbidden
        return payload
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def main() -> int:
    raw_root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
    project_root = normalize_project_root(raw_root)
    core_root = resolve_core_root(project_root)
    plugin_root = resolve_plugin_root(project_root)
    errors: list[str] = []

    init_version = extract_init_version(core_root)
    pyproject_version = extract_pyproject_version(core_root)
    if not init_version.startswith(pyproject_version):
        errors.append(f"version mismatch: __version__={init_version}, pyproject={pyproject_version}")
    if version_tuple(pyproject_version) < (0, 3, 21):
        errors.append(f"version regression: expected >= 0.3.21, got {pyproject_version}")

    life_kernel = core_root / "cevita" / "life_kernel.py"
    assert_not_contains(life_kernel, 'LIFE_KERNEL_VERSION = "0.3.3"', "life kernel version", errors)
    assert_contains(life_kernel, "LIFE_KERNEL_VERSION = __version__", "life kernel version", errors)

    licensing = core_root / "cevita" / "licensing.py"
    assert_not_contains(licensing, "Cevita-license-sync/0.3.3", "license user agent", errors)
    assert_contains(licensing, "commercial_activate_online", "license online activation client", errors)
    assert_contains(licensing, "activation_key_hash", "commercial order activation key hash", errors)
    assert_contains(licensing, "seat_limit_exceeded", "commercial one-machine seat guard", errors)

    license_server = core_root / "cevita" / "license_server.py"
    assert_contains(license_server, "/commercial/activation/activate", "customer online activation endpoint", errors)
    assert_contains(license_server, "/updates/latest", "public update manifest endpoint", errors)

    update_module = core_root / "cevita" / "update.py"
    if not update_module.exists():
        errors.append(f"missing update module: {update_module}")
    else:
        assert_contains(update_module, "check_for_update", "update check helper", errors)
        assert_contains(update_module, "download_update", "update download helper", errors)
        assert_contains(update_module, "sha256_mismatch", "update package checksum guard", errors)

    permissions = read(core_root / "cevita" / "permissions.py")
    for action in sorted(REQUIRED_PERMISSION_ACTIONS):
        if f'"{action}"' not in permissions:
            errors.append(f"permissions: missing explicit action {action}")

    quality_gate = core_root / "cevita" / "quality_gate.py"
    assert_contains(quality_gate, "docx_party_opening_no_tables", "DOCX opening party table guard", errors)
    assert_contains(quality_gate, "Contract/MOU opening party information", "DOCX opening party table rule", errors)
    assert_contains(quality_gate, "docx_no_italic", "DOCX no italic guard", errors)
    assert_contains(quality_gate, "docx_compact_spacing", "DOCX compact spacing guard", errors)
    assert_contains(quality_gate, "docx_table_widths", "DOCX table width density guard", errors)
    assert_contains(quality_gate, "xlsx_table_widths", "XLSX table width density guard", errors)

    local_compute = core_root / "cevita" / "local_compute.py"
    assert_contains(local_compute, "gpu_idle_learning_allowed", "local compute owner GPU consent", errors)
    assert_contains(local_compute, "gpu_backend_active", "local compute active GPU truth field", errors)
    assert_contains(local_compute, "owner_has_not_allowed_idle_gpu_learning", "local compute blocked reason", errors)
    assert_contains(local_compute, "LOCAL_COMPUTE_VERSION", "local compute version field", errors)

    cli = core_root / "cevita" / "cli.py"
    assert_contains(cli, "local-compute-status", "CLI local compute status command", errors)
    assert_contains(cli, "idle-gpu-consent", "CLI idle GPU consent command", errors)
    assert_contains(cli, "delivery-protocol", "CLI delivery evidence protocol command", errors)
    assert_contains(cli, "license-online-activate", "CLI online activation command", errors)
    assert_contains(cli, "update-check", "CLI update check command", errors)
    assert_contains(cli, "update-download", "CLI update download command", errors)
    assert_contains(cli, "update-manifest", "CLI update manifest command", errors)

    mcp = core_root / "cevita" / "mcp_server.py"
    assert_contains(mcp, "cevita_local_compute_status", "MCP local compute status tool", errors)
    assert_contains(mcp, "cevita_idle_gpu_consent", "MCP idle GPU consent tool", errors)
    assert_contains(mcp, "cevita_delivery_protocol", "MCP delivery evidence protocol tool", errors)
    assert_contains(mcp, "cevita_license_online_activate", "MCP online activation tool", errors)
    assert_contains(mcp, "cevita_update_check", "MCP update check tool", errors)
    assert_contains(mcp, "cevita_update_download", "MCP update download tool", errors)
    assert_contains(mcp, "cevita_update_manifest", "MCP update manifest tool", errors)

    delivery_protocol = core_root / "cevita" / "delivery_protocol.py"
    if not delivery_protocol.exists():
        errors.append(f"missing delivery evidence protocol: {delivery_protocol}")
    else:
        assert_contains(delivery_protocol, "Cevita Delivery Evidence Protocol", "delivery evidence protocol identity", errors)
        assert_contains(delivery_protocol, "build_or_syntax_check", "delivery build evidence requirement", errors)
        assert_contains(delivery_protocol, "cleanup_audit", "delivery cleanup evidence requirement", errors)

    hotfix_test = core_root / "tests" / "owner_password_prompt_hotfix_test.py"
    if not hotfix_test.exists():
        errors.append(f"missing owner password prompt hotfix test: {hotfix_test}")
    else:
        assert_contains(hotfix_test, "local_confirmation=True", "owner prompt hotfix local confirmation test", errors)
        assert_contains(hotfix_test, "unsupported_high_risk_action", "owner prompt hotfix L4 block test", errors)

    party_table_test = core_root / "tests" / "docx_party_table_quality_gate_test.py"
    if not party_table_test.exists():
        errors.append(f"missing DOCX opening party table quality-gate test: {party_table_test}")
    else:
        assert_contains(party_table_test, "bad_opening_party_table.docx", "DOCX party table regression test", errors)

    chairman_style_test = core_root / "tests" / "chairman_file_style_quality_gate_test.py"
    if not chairman_style_test.exists():
        errors.append(f"missing Chairman file style quality-gate test: {chairman_style_test}")
    else:
        assert_contains(chairman_style_test, "bad_equal_width_table.docx", "Chairman table width regression test", errors)
        assert_contains(chairman_style_test, "bad_italic_spacing.docx", "Chairman italic and spacing regression test", errors)

    activation_update_test = core_root / "tests" / "update_and_activation_flow_test.py"
    if not activation_update_test.exists():
        errors.append(f"missing customer activation/update flow test: {activation_update_test}")
    else:
        assert_contains(activation_update_test, "invalid_activation_key", "customer activation key regression test", errors)
        assert_contains(activation_update_test, "seat_limit_exceeded", "one-machine customer activation regression test", errors)
        assert_contains(activation_update_test, "download_update", "update download regression test", errors)

    plugin_json = plugin_root / ".codex-plugin" / "plugin.json"
    assert_contains(plugin_json, pyproject_version, "plugin manifest version", errors)
    mcp_json = plugin_root / ".mcp.json"
    assert_not_contains(mcp_json, "cevita_installer_smoke", "plugin MCP config smoke path", errors)
    assert_not_contains(mcp_json, "D:\\\\Temp\\\\", "plugin MCP config temp path", errors)

    install_cevita_ps1 = plugin_root / "scripts" / "install_cevita.ps1"
    assert_contains(install_cevita_ps1, "Test-CevitaSourceRoot", "installer supports current source root detection", errors)
    assert_contains(install_cevita_ps1, "Resolve-SourceCore", "installer supports current dev core layout", errors)
    assert_contains(install_cevita_ps1, "$activationCustomerForRequest", "core installer default activation customer", errors)
    assert_not_contains(
        install_cevita_ps1,
        '"--activation-customer", $ActivationCustomer,',
        "core installer empty activation customer",
        errors,
    )

    upgrade_ps1 = plugin_root / "scripts" / "upgrade_cleanup.ps1"
    assert_contains(upgrade_ps1, "(Join-Path $env:APPDATA", "upgrade cleanup startup array", errors)
    assert_contains(upgrade_ps1, "(Join-Path $env:ProgramData", "upgrade cleanup startup array", errors)

    diagnostics_ps1 = plugin_root / "scripts" / "collect_cevita_diagnostics.ps1"
    assert_not_contains(diagnostics_ps1, "RELEASE_NOTES_0.2.1.md", "diagnostics stale release note", errors)
    assert_contains(diagnostics_ps1, "RELEASE_NOTES_0.3.19_OWNER_PASSWORD_HOTFIX.md", "diagnostics current release note", errors)
    assert_contains(diagnostics_ps1, "RELEASE_NOTES_0.3.18_COMMERCIAL_HARDENING.md", "diagnostics previous release note", errors)
    assert_contains(diagnostics_ps1, "RELEASE_NOTES_0.3.17_COMMERCIAL_INSTALLER_UX.md", "diagnostics previous release note", errors)
    assert_contains(diagnostics_ps1, "RELEASE_NOTES_0.3.16_IDLE_GPU_LOCAL_LEARNING.md", "diagnostics current release note", errors)
    assert_contains(diagnostics_ps1, "RELEASE_NOTES_0.3.15_NO_CONSOLE_RESIDENT.md", "diagnostics current release note", errors)

    naming_check = project_root / "scripts" / "check_cevita_public_naming.py"
    if naming_check.exists():
        result = subprocess.run(
            [sys.executable, str(naming_check), "--root", str(project_root), "--json"],
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            errors.append(f"public naming check failed: {result.stdout or result.stderr}")
    else:
        errors.append(f"missing public naming checker: {naming_check}")

    package_payload = run_package_builder(project_root, errors)

    payload = {
        "ok": not errors,
        "project_root": str(project_root),
        "core_root": str(core_root),
        "plugin_root": str(plugin_root),
        "init_version": init_version,
        "pyproject_version": pyproject_version,
        "package": package_payload,
        "errors": errors,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

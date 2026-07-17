from __future__ import annotations

import argparse
import json
import os
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from check_cevita_public_naming import scan_file


EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    ".pytest_cache",
    ".mypy_cache",
}

EXCLUDED_SUFFIXES = {
    ".pyc",
    ".pyo",
    ".db",
    ".sqlite",
    ".sqlite3",
    ".pptx",
    ".docx",
    ".pdf",
    ".zip",
    ".7z",
    ".rar",
}

REQUIRED_FILES = [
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
    "cevita_core/cevita/learning_vault.py",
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
    "plugins/cevita/skills/cevita-orchestrator/scripts/route_task.py",
    "plugins/cevita/skills/cevita-orchestrator/references/routing_matrix.md",
]

TEXT_SUFFIXES = {
    ".json",
    ".md",
    ".mjs",
    ".ps1",
    ".py",
    ".sh",
    ".toml",
    ".txt",
    ".yaml",
    ".yml",
}

PACKAGE_MCP_TEMPLATE = {
    "mcpServers": {
        "cevita": {
            "command": "python",
            "args": ["-m", "cevita.mcp_server"],
            "env": {
                "CEVITA_HOME": "D:\\Cevita\\runtime",
                "PYTHONPATH": "D:\\Cevita\\core",
                "PYTHONUTF8": "1",
                "PYTHONIOENCODING": "utf-8",
            },
        }
    }
}


@dataclass
class PackageResult:
    zip_path: Path
    version: str
    file_count: int
    size_bytes: int
    required_ok: bool
    forbidden_entries: list[str]


@dataclass(frozen=True)
class FileEntry:
    source: Path
    archive_name: str


@dataclass(frozen=True)
class SourceLayout:
    root: Path
    core_root: Path
    plugin_root: Path
    marketplace_json: Path


def _personal_marketplace_root() -> Path:
    profile = os.environ.get("USERPROFILE")
    if profile:
        return Path(profile) / "cevita_marketplace"
    return Path.home() / "cevita_marketplace"


def _has_core(path: Path) -> bool:
    return (path / "pyproject.toml").exists() and (path / "cevita" / "__init__.py").exists()


def resolve_core_root(root: Path, override: Path | None = None) -> Path:
    candidates = []
    if override:
        candidates.append(override)
    candidates.extend([root / "cevita_core", root / "core", root])
    for candidate in candidates:
        candidate = candidate.resolve()
        if _has_core(candidate):
            return candidate
    searched = [str(candidate) for candidate in candidates]
    raise RuntimeError(f"Cannot locate Cevita core source. Searched: {searched}")


def resolve_plugin_root(root: Path, override: Path | None = None) -> Path:
    candidates = []
    if override:
        candidates.append(override)
    candidates.extend(
        [
            root / "plugins" / "cevita",
            _personal_marketplace_root() / "plugins" / "cevita",
        ]
    )
    for candidate in candidates:
        candidate = candidate.resolve()
        if (candidate / ".codex-plugin" / "plugin.json").exists():
            return candidate
    searched = [str(candidate) for candidate in candidates]
    raise RuntimeError(f"Cannot locate Cevita plugin source. Searched: {searched}")


def resolve_marketplace_json(root: Path, override: Path | None = None) -> Path:
    candidates = []
    if override:
        candidates.append(override)
    candidates.extend(
        [
            root / ".agents" / "plugins" / "marketplace.json",
            _personal_marketplace_root() / ".agents" / "plugins" / "marketplace.json",
        ]
    )
    for candidate in candidates:
        candidate = candidate.resolve()
        if candidate.exists():
            return candidate
    searched = [str(candidate) for candidate in candidates]
    raise RuntimeError(f"Cannot locate Cevita marketplace.json. Searched: {searched}")


def resolve_sources(
    root: Path,
    *,
    core_root: Path | None = None,
    plugin_root: Path | None = None,
    marketplace_json: Path | None = None,
) -> SourceLayout:
    root = root.resolve()
    return SourceLayout(
        root=root,
        core_root=resolve_core_root(root, core_root),
        plugin_root=resolve_plugin_root(root, plugin_root),
        marketplace_json=resolve_marketplace_json(root, marketplace_json),
    )


def read_version(core_root: Path) -> str:
    init_text = (core_root / "cevita" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__\s*=\s*"([^"]+)"', init_text)
    if not match:
        raise RuntimeError(f"Cannot read Cevita version from {core_root / 'cevita' / '__init__.py'}")
    return match.group(1)


def should_include(path: Path, source_root: Path) -> bool:
    rel = path.relative_to(source_root)
    parts = set(rel.parts)
    if parts & EXCLUDED_DIRS:
        return False
    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return False
    if any(part.endswith(".egg-info") for part in rel.parts):
        return False
    return True


def _add_file(entries: list[FileEntry], source: Path, archive_name: str, source_root: Path) -> None:
    if source.exists() and source.is_file() and should_include(source, source_root):
        entries.append(FileEntry(source=source, archive_name=archive_name.replace("\\", "/")))


def _add_tree(entries: list[FileEntry], source_root: Path, archive_prefix: str) -> None:
    if not source_root.exists():
        return
    for path in source_root.rglob("*"):
        if path.is_file() and should_include(path, source_root):
            rel = path.relative_to(source_root).as_posix()
            entries.append(FileEntry(source=path, archive_name=f"{archive_prefix.rstrip('/')}/{rel}"))


def iter_package_files(layout: SourceLayout) -> list[FileEntry]:
    entries: list[FileEntry] = []
    _add_file(entries, layout.root / "LICENSE", "LICENSE", layout.root)
    _add_file(entries, layout.root / "NOTICE", "NOTICE", layout.root)
    _add_file(entries, layout.root / "INSTALL_FOR_TESTERS.md", "INSTALL_FOR_TESTERS.md", layout.root)
    _add_file(entries, layout.root / "START_HERE.ps1", "START_HERE.ps1", layout.root)
    _add_file(entries, layout.root / "START_HERE.sh", "START_HERE.sh", layout.root)
    _add_file(entries, layout.root / "install.py", "install.py", layout.root)
    _add_file(entries, layout.root / "install_for_testers.ps1", "install_for_testers.ps1", layout.root)
    _add_file(entries, layout.root / "install_for_testers.sh", "install_for_testers.sh", layout.root)
    _add_file(entries, layout.root / "RELEASE_NOTES_0.3.25.md", "RELEASE_NOTES_0.3.25.md", layout.root)
    _add_file(
        entries,
        layout.root / "RELEASE_NOTES_GITHUB_PUBLIC_R1_20260717.md",
        "RELEASE_NOTES_GITHUB_PUBLIC_R1_20260717.md",
        layout.root,
    )
    _add_file(
        entries,
        layout.root / "scripts" / "build_cevita_tester_package.py",
        "scripts/build_cevita_tester_package.py",
        layout.root,
    )
    _add_file(
        entries,
        layout.root / "scripts" / "check_cevita_public_naming.py",
        "scripts/check_cevita_public_naming.py",
        layout.root,
    )
    _add_file(entries, layout.marketplace_json, ".agents/plugins/marketplace.json", layout.marketplace_json.parent)
    _add_file(entries, layout.core_root / "pyproject.toml", "cevita_core/pyproject.toml", layout.core_root)
    _add_tree(entries, layout.core_root / "cevita", "cevita_core/cevita")
    _add_tree(entries, layout.core_root / "tests", "cevita_core/tests")
    _add_tree(entries, layout.plugin_root, "plugins/cevita")

    by_archive: dict[str, FileEntry] = {}
    for entry in entries:
        by_archive[entry.archive_name] = entry
    return [by_archive[name] for name in sorted(by_archive)]


def validate_entries(names: list[str]) -> tuple[bool, list[str]]:
    required_ok = all(name in names for name in REQUIRED_FILES)
    forbidden_entries = [
        name
        for name in names
        if any(part in name.split("/") for part in EXCLUDED_DIRS)
        or Path(name).suffix.lower() in EXCLUDED_SUFFIXES
        or "/cevita_runtime/" in f"/{name.lower()}/"
        or "/cevita_local/runtime/" in f"/{name.lower()}/"
    ]
    return required_ok, forbidden_entries


def run_public_naming_check(entries: list[FileEntry]) -> None:
    hits: list[dict[str, object]] = []
    for entry in entries:
        if entry.source.suffix.lower() not in TEXT_SUFFIXES:
            continue
        hits.extend(scan_file(entry.source))
    if hits:
        detail = {
            "hits": hits[:20],
        }
        raise RuntimeError(f"Cevita public naming check failed: {json.dumps(detail, ensure_ascii=False)}")


def build_package(
    root: Path,
    output_dir: Path,
    version: str | None = None,
    stamp: str | None = None,
    core_root: Path | None = None,
    plugin_root: Path | None = None,
    marketplace_json: Path | None = None,
) -> PackageResult:
    layout = resolve_sources(root, core_root=core_root, plugin_root=plugin_root, marketplace_json=marketplace_json)
    entries = iter_package_files(layout)
    run_public_naming_check(entries)
    output_dir.mkdir(parents=True, exist_ok=True)
    version = version or read_version(layout.core_root)
    stamp = stamp or datetime.now().strftime("%Y%m%d")
    zip_path = output_dir / f"Cevita_tester_{version}_{stamp}.zip"

    if zip_path.exists():
        zip_path.unlink()

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for entry in entries:
            if entry.archive_name == "plugins/cevita/.mcp.json":
                zf.writestr(
                    entry.archive_name,
                    json.dumps(PACKAGE_MCP_TEMPLATE, ensure_ascii=False, indent=2) + "\n",
                )
            else:
                zf.write(entry.source, entry.archive_name)

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()

    required_ok, forbidden_entries = validate_entries(names)
    result = PackageResult(
        zip_path=zip_path,
        version=version,
        file_count=len(names),
        size_bytes=zip_path.stat().st_size,
        required_ok=required_ok,
        forbidden_entries=forbidden_entries,
    )

    if not required_ok:
        missing = [name for name in REQUIRED_FILES if name not in names]
        raise RuntimeError(f"Package is missing required files: {missing}")
    if forbidden_entries:
        raise RuntimeError(f"Package contains forbidden entries: {forbidden_entries[:20]}")

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a Cevita external tester package.")
    parser.add_argument("--root", default=".", help="project root")
    parser.add_argument("--out", default="output", help="output directory")
    parser.add_argument("--version", help="override package version")
    parser.add_argument("--stamp", help="override date stamp, defaults to YYYYMMDD")
    parser.add_argument("--core-root", help="override Cevita core source root")
    parser.add_argument("--plugin-root", help="override Cevita plugin source root")
    parser.add_argument("--marketplace-json", help="override personal marketplace.json path")
    parser.add_argument("--json", action="store_true", help="print JSON result")
    args = parser.parse_args()

    result = build_package(
        root=Path(args.root),
        output_dir=Path(args.out),
        version=args.version,
        stamp=args.stamp,
        core_root=Path(args.core_root) if args.core_root else None,
        plugin_root=Path(args.plugin_root) if args.plugin_root else None,
        marketplace_json=Path(args.marketplace_json) if args.marketplace_json else None,
    )
    payload = {
        "status": "ok",
        "zip_path": str(result.zip_path),
        "version": result.version,
        "file_count": result.file_count,
        "size_bytes": result.size_bytes,
        "required_ok": result.required_ok,
        "forbidden_entries": result.forbidden_entries,
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"Built {result.zip_path} ({result.file_count} files, {result.size_bytes} bytes)")


if __name__ == "__main__":
    main()

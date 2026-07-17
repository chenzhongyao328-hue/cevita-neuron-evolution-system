from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .config import CevitaPaths
from .store import CevitaStore


MIN_C_DRIVE_FREE_GB = 20.0
DOWNLOAD_ARCHIVE_MIN_BYTES = 100 * 1024 * 1024


@dataclass
class CleanupCandidate:
    id: str
    path: str
    kind: str
    recommended_action: str
    reason: str
    safety: str
    size_bytes: int
    age_days: float
    auto_execute: bool = False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp() -> str:
    return _now().strftime("%Y%m%d-%H%M%S")


def _user_profile() -> Path:
    return Path(os.environ.get("CEVITA_TEST_USERPROFILE") or Path.home()).expanduser()


def _is_link_path(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
        is_junction = getattr(path, "is_junction", None)
        return bool(is_junction and is_junction())
    except OSError:
        return False


def _path_size(path: Path) -> int:
    try:
        if _is_link_path(path):
            return 0
        if path.is_file():
            return path.stat().st_size
        total = 0
        for child in path.rglob("*"):
            try:
                if _is_link_path(child):
                    continue
                if child.is_file():
                    total += child.stat().st_size
            except OSError:
                continue
        return total
    except OSError:
        return 0


def _age_days(path: Path) -> float:
    try:
        dt = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
        return max((_now() - dt).total_seconds() / 86400, 0)
    except OSError:
        return 0.0


def _drive_usage(path: Path) -> dict[str, Any]:
    try:
        usage = shutil.disk_usage(path.anchor or path)
        return {
            "drive": path.anchor,
            "total_bytes": usage.total,
            "used_bytes": usage.used,
            "free_bytes": usage.free,
            "free_percent": round(usage.free / usage.total * 100, 2) if usage.total else 0,
        }
    except OSError:
        return {"drive": path.anchor, "error": "disk usage unavailable"}


def _candidate(
    path: Path,
    *,
    kind: str,
    action: str,
    reason: str,
    safety: str,
    auto_execute: bool,
) -> CleanupCandidate:
    return CleanupCandidate(
        id=f"clean-{abs(hash(str(path.resolve()).lower())):x}"[:18],
        path=str(path),
        kind=kind,
        recommended_action=action,
        reason=reason,
        safety=safety,
        size_bytes=_path_size(path),
        age_days=round(_age_days(path), 2),
        auto_execute=auto_execute,
    )


def choose_archive_root(preferred: str | None = None) -> Path:
    if preferred:
        return Path(preferred).expanduser()
    for root in [Path("E:/cevita_archive"), Path("D:/cevita_archive")]:
        if root.drive and Path(root.drive + "/").exists():
            return root
    return Path.home() / "Documents" / "cevita_archive"


def _c_drive_status(min_free_gb: float = MIN_C_DRIVE_FREE_GB) -> dict[str, Any]:
    usage = _drive_usage(Path("C:/"))
    free_bytes = int(usage.get("free_bytes", 0) or 0)
    free_gb = round(free_bytes / (1024**3), 2)
    usage["free_gb"] = free_gb
    usage["min_free_gb"] = min_free_gb
    usage["ok"] = free_gb >= min_free_gb
    return usage


def _safe_under(path: Path, roots: Iterable[Path]) -> bool:
    try:
        resolved = path.resolve()
        for root in roots:
            root_resolved = root.resolve()
            if resolved == root_resolved or root_resolved in resolved.parents:
                return True
    except OSError:
        return False
    return False


def _download_min_bytes() -> int:
    raw = os.environ.get("CEVITA_CLEANUP_DOWNLOAD_MIN_BYTES")
    if raw:
        try:
            return max(int(raw), 0)
        except ValueError:
            return DOWNLOAD_ARCHIVE_MIN_BYTES
    return DOWNLOAD_ARCHIVE_MIN_BYTES


def _add_candidate_if_existing(
    candidates: list[CleanupCandidate],
    target: Path,
    *,
    kind: str,
    action: str,
    reason: str,
    safety: str,
    auto_execute: bool,
    min_size_bytes: int = 1,
    min_age_days: float = 0,
) -> None:
    if not target.exists() or _is_link_path(target):
        return
    size = _path_size(target)
    if size < min_size_bytes or _age_days(target) < min_age_days:
        return
    candidates.append(
        _candidate(
            target,
            kind=kind,
            action=action,
            reason=reason,
            safety=safety,
            auto_execute=auto_execute,
        )
    )


def _discover_download_candidates(candidates: list[CleanupCandidate], min_age_days: float) -> None:
    downloads = _user_profile() / "Downloads"
    if not downloads.exists():
        return
    installer_exts = {".iso", ".img", ".msi", ".exe", ".zip", ".7z", ".rar"}
    name_markers = (
        "installer",
        "setup",
        "windows",
        "win11",
        "rufus",
        "anydesk",
        "codex",
        "chatgpt",
        "download",
    )
    min_size = _download_min_bytes()
    for target in downloads.iterdir():
        try:
            if not target.is_file() or target.suffix.lower() not in installer_exts:
                continue
            name = target.name.lower()
            if target.stat().st_size < min_size and not any(marker in name for marker in name_markers):
                continue
            _add_candidate_if_existing(
                candidates,
                target,
                kind="download-installer-or-image",
                action="move",
                reason="Installer, archive or disk image in Downloads; preserve it by moving to D/E archive when C drive pressure is high.",
                safety="move-preferred-confirm-first",
                auto_execute=False,
                min_size_bytes=1,
                min_age_days=min_age_days,
            )
        except OSError:
            continue


def _discover_browser_cache_candidates(candidates: list[CleanupCandidate], min_age_days: float) -> None:
    local = _user_profile() / "AppData" / "Local"
    browser_cache_roots = [
        local / "Google" / "Chrome" / "User Data" / "Default" / "Cache",
        local / "Google" / "Chrome" / "User Data" / "Default" / "Code Cache",
        local / "Google" / "Chrome" / "User Data" / "Default" / "GPUCache",
        local / "Google" / "Chrome" / "User Data" / "Default" / "GrShaderCache",
        local / "Google" / "Chrome" / "User Data" / "Default" / "DawnCache",
        local / "Google" / "Chrome" / "User Data" / "Default" / "Service Worker" / "CacheStorage",
        local / "Google" / "Chrome" / "User Data" / "Default" / "Service Worker" / "ScriptCache",
        local / "Microsoft" / "Edge" / "User Data" / "Default" / "Cache",
        local / "Microsoft" / "Edge" / "User Data" / "Default" / "Code Cache",
        local / "Microsoft" / "Edge" / "User Data" / "Default" / "GPUCache",
        local / "CrashDumps",
    ]
    for target in browser_cache_roots:
        _add_candidate_if_existing(
            candidates,
            target,
            kind="regenerable-user-cache",
            action="delete",
            reason="Regenerable browser/app cache on C drive; deleting it does not remove final deliverables.",
            safety="safe-regenerable-cache",
            auto_execute=True,
            min_size_bytes=1,
            min_age_days=min_age_days,
        )


def _discover_codex_storage_candidates(candidates: list[CleanupCandidate], min_age_days: float) -> None:
    profile = _user_profile()
    codex_root = profile / ".codex"
    runtime_cache = profile / ".cache" / "codex-runtimes"
    generated_targets = [
        codex_root / ".tmp",
        codex_root / "cache",
    ]
    for target in generated_targets:
        _add_candidate_if_existing(
            candidates,
            target,
            kind="codex-generated-cache",
            action="delete",
            reason="Regenerable Codex cache on C drive.",
            safety="safe-generated",
            auto_execute=True,
            min_size_bytes=1,
            min_age_days=min_age_days,
        )

    for target, label in [
        (codex_root / ".sandbox-bin", "Codex sandbox binary cache"),
        (runtime_cache, "Codex bundled runtime cache"),
    ]:
        _add_candidate_if_existing(
            candidates,
            target,
            kind="codex-heavy-cache",
            action="move",
            reason=f"{label} is large but reusable; move to D/E archive with a junction, not deletion.",
            safety="junction-move-confirm-first",
            auto_execute=False,
            min_size_bytes=50 * 1024 * 1024,
            min_age_days=min_age_days,
        )

    sessions = codex_root / "sessions"
    _add_candidate_if_existing(
        candidates,
        sessions,
        kind="codex-session-history",
        action="review",
        reason="Codex session history can be large, but it may contain active context and must not be moved or deleted without Chairman authorization.",
        safety="audit-only-chairman-approval-required",
        auto_execute=False,
        min_size_bytes=1024 * 1024 * 1024,
        min_age_days=0,
    )


def discover_c_drive_steward_candidates(min_age_days: float = 0) -> list[CleanupCandidate]:
    candidates: list[CleanupCandidate] = []
    _discover_download_candidates(candidates, min_age_days)
    _discover_browser_cache_candidates(candidates, min_age_days)
    _discover_codex_storage_candidates(candidates, min_age_days)
    return candidates


def discover_cleanup_candidates(
    paths: CevitaPaths,
    project_root: str | None = None,
    min_age_days: float = 0,
    include_system_temp: bool = False,
    include_heavy_dev: bool = False,
    include_c_drive_steward: bool = True,
) -> list[CleanupCandidate]:
    root = Path(project_root).expanduser().resolve() if project_root else None
    candidates: list[CleanupCandidate] = []

    if root and root.exists():
        for name in ["cevita_runtime_test", "cevita_runtime_mcp_test", "cevita_runtime_daemon_test", ".tmp_plugin_scaffold"]:
            target = root / name
            if target.exists() and _age_days(target) >= min_age_days:
                candidates.append(
                    _candidate(
                        target,
                        kind="test-runtime",
                        action="delete",
                        reason="Rebuildable cevita test/runtime scaffold left by validation.",
                        safety="safe-generated",
                        auto_execute=True,
                    )
                )

        generated_paths = [
            root / "cevita_visualizer" / "dist",
            root / "output" / "playwright",
            root / "output" / "server",
        ]
        for target in generated_paths:
            if target.exists() and _age_days(target) >= min_age_days:
                candidates.append(
                    _candidate(
                        target,
                        kind="generated-artifact",
                        action="move",
                        reason="Generated validation/build output; useful for evidence but can be archived off C drive.",
                        safety="move-preferred",
                        auto_execute=False,
                    )
                )

        heavy = root / "cevita_visualizer" / "node_modules"
        if include_heavy_dev and heavy.exists():
            candidates.append(
                _candidate(
                    heavy,
                    kind="heavy-dev-cache",
                    action="move",
                    reason="Large rebuildable Node dependency folder. Move only when current development session no longer needs it.",
                    safety="confirm-first",
                    auto_execute=False,
                )
            )

    if include_system_temp:
        temp = _user_profile() / "AppData" / "Local" / "Temp"
        patterns = ["codex-*", "pip-*", "playwright-*"]
        for pattern in patterns:
            for target in temp.glob(pattern):
                if target.exists() and _age_days(target) >= max(min_age_days, 1):
                    candidates.append(
                        _candidate(
                            target,
                            kind="system-temp",
                            action="delete",
                            reason="Temporary tool cache under user Temp; only included when system-temp audit is enabled.",
                            safety="age-gated-temp",
                            auto_execute=True,
                        )
                    )

    if include_c_drive_steward:
        candidates.extend(discover_c_drive_steward_candidates(min_age_days=min_age_days))

    return candidates


def audit_cleanup(
    paths: CevitaPaths,
    project_root: str | None = None,
    archive_root: str | None = None,
    min_age_days: float = 0,
    include_system_temp: bool = False,
    include_heavy_dev: bool = False,
    include_c_drive_steward: bool = True,
    min_c_drive_free_gb: float = MIN_C_DRIVE_FREE_GB,
    write_report: bool = True,
) -> dict[str, Any]:
    project = Path(project_root).expanduser().resolve() if project_root else None
    archive = choose_archive_root(archive_root)
    candidates = discover_cleanup_candidates(
        paths,
        project_root=project_root,
        min_age_days=min_age_days,
        include_system_temp=include_system_temp,
        include_heavy_dev=include_heavy_dev,
        include_c_drive_steward=include_c_drive_steward,
    )
    report = {
        "ok": True,
        "mode": "audit",
        "checked_at": _now().isoformat(timespec="seconds"),
        "cevita_home": str(paths.home),
        "project_root": str(project) if project else None,
        "archive_root": str(archive),
        "c_drive": _c_drive_status(min_free_gb=min_c_drive_free_gb),
        "c_drive_steward_enabled": include_c_drive_steward,
        "candidate_count": len(candidates),
        "reclaimable_bytes": sum(item.size_bytes for item in candidates),
        "auto_reclaimable_bytes": sum(item.size_bytes for item in candidates if item.auto_execute),
        "audit_only_bytes": sum(item.size_bytes for item in candidates if item.recommended_action == "review"),
        "candidates": [asdict(item) for item in candidates],
    }
    if write_report:
        _write_cleanup_report(paths, report)
    CevitaStore(paths).write_audit(
        event="cleanup.audit",
        action="cleanup.audit",
        target=str(project or paths.home),
        risk_level="L0",
        result="ok",
        reason="cleanup audit completed",
        evidence=[item.path for item in candidates],
    )
    return report


def _archive_destination(archive_root: Path, source: Path) -> Path:
    anchor_name = source.anchor.replace(":\\", "").replace(":/", "") or "root"
    relative_parts = [part for part in source.parts if part not in {source.anchor, "\\", "/"}]
    return archive_root / _stamp() / anchor_name / Path(*relative_parts)


def run_cleanup(
    paths: CevitaPaths,
    project_root: str | None = None,
    archive_root: str | None = None,
    min_age_days: float = 0,
    include_system_temp: bool = False,
    include_heavy_dev: bool = False,
    include_c_drive_steward: bool = True,
    min_c_drive_free_gb: float = MIN_C_DRIVE_FREE_GB,
    execute: bool = False,
    move_generated: bool = False,
) -> dict[str, Any]:
    project = Path(project_root).expanduser().resolve() if project_root else None
    archive = choose_archive_root(archive_root)
    candidates = discover_cleanup_candidates(
        paths,
        project_root=project_root,
        min_age_days=min_age_days,
        include_system_temp=include_system_temp,
        include_heavy_dev=include_heavy_dev,
        include_c_drive_steward=include_c_drive_steward,
    )
    allowed_roots = [paths.home]
    if project:
        allowed_roots.append(project)
    if include_system_temp:
        allowed_roots.append(_user_profile() / "AppData" / "Local" / "Temp")
    if include_c_drive_steward:
        profile = _user_profile()
        allowed_roots.extend(
            [
                profile / "Downloads",
                profile / ".codex",
                profile / ".cache",
                profile / "AppData" / "Local" / "Google" / "Chrome" / "User Data",
                profile / "AppData" / "Local" / "Microsoft" / "Edge" / "User Data",
                profile / "AppData" / "Local" / "CrashDumps",
            ]
        )

    actions: list[dict[str, Any]] = []
    for item in candidates:
        source = Path(item.path)
        eligible = item.auto_execute or (
            move_generated and item.recommended_action == "move" and item.kind == "generated-artifact"
        )
        action: dict[str, Any] = {**asdict(item), "executed": False, "result": "skipped"}
        if not execute:
            action["result"] = "dry-run"
        elif not eligible:
            action["result"] = "needs-confirmation"
        elif not _safe_under(source, allowed_roots):
            action["result"] = "blocked-outside-allowed-roots"
        elif not source.exists():
            action["result"] = "already-missing"
        else:
            try:
                if item.recommended_action == "delete":
                    if source.is_dir():
                        shutil.rmtree(source)
                    else:
                        source.unlink()
                    action["executed"] = True
                    action["result"] = "deleted"
                elif item.recommended_action == "move":
                    destination = _archive_destination(archive, source)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    action["destination"] = str(destination)
                    shutil.move(str(source), str(destination))
                    action["executed"] = True
                    action["result"] = "moved"
            except PermissionError as exc:
                action["executed"] = False
                action["source_still_exists"] = source.exists()
                if item.recommended_action == "move" and action.get("destination") and Path(action["destination"]).exists():
                    action["result"] = "partial-copied-source-in-use"
                else:
                    action["result"] = "in-use-skipped"
                action["error"] = f"{type(exc).__name__}: {exc}"
            except OSError as exc:
                action["executed"] = False
                action["source_still_exists"] = source.exists()
                action["result"] = "failed"
                action["error"] = f"{type(exc).__name__}: {exc}"
        actions.append(action)

    report = {
        "ok": True,
        "mode": "execute" if execute else "dry-run",
        "checked_at": _now().isoformat(timespec="seconds"),
        "cevita_home": str(paths.home),
        "project_root": str(project) if project else None,
        "archive_root": str(archive),
        "c_drive": _c_drive_status(min_free_gb=min_c_drive_free_gb),
        "c_drive_steward_enabled": include_c_drive_steward,
        "actions": actions,
        "executed_count": sum(1 for item in actions if item.get("executed")),
        "planned_reclaimable_bytes": sum(item.size_bytes for item in candidates),
        "executed_bytes": sum(item["size_bytes"] for item in actions if item.get("executed")),
    }
    _write_cleanup_report(paths, report)
    CevitaStore(paths).write_audit(
        event="cleanup.run",
        action="cleanup.run",
        target=str(project or paths.home),
        risk_level="L1" if execute else "L0",
        result="ok",
        reason=f"cleanup {'executed' if execute else 'dry-run'} completed",
        evidence=[item["path"] for item in actions if item.get("executed")],
    )
    return report


def _write_cleanup_report(paths: CevitaPaths, report: dict[str, Any]) -> None:
    paths.reports.mkdir(parents=True, exist_ok=True)
    json_path = paths.reports / "cleanup_latest.json"
    md_path = paths.reports / "cleanup_latest.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8-sig", newline="\n")
    lines = [
        "# cevita Cleanup Report",
        "",
        f"- mode: {report.get('mode')}",
        f"- checked_at: {report.get('checked_at')}",
        f"- project_root: {report.get('project_root')}",
        f"- archive_root: {report.get('archive_root')}",
        f"- reclaimable_bytes: {report.get('reclaimable_bytes', report.get('planned_reclaimable_bytes', 0))}",
        "",
    ]
    items = report.get("candidates") or report.get("actions") or []
    for item in items:
        status = item.get("result", item.get("recommended_action", "candidate"))
        lines.append(f"- {status}: {item.get('path')} ({item.get('size_bytes')} bytes) - {item.get('reason')}")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig", newline="\n")
    report["report_path"] = str(md_path)
    report["json_path"] = str(json_path)


from __future__ import annotations

import ctypes
import os
import platform
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .auth import has_capability, owner_session_status
from .config import CevitaPaths


RISK_BY_ACTION = {
    "file.read": "L0",
    "memory.search": "L0",
    "quality_gate": "L1",
    "memory.add": "L1",
    "file.write": "L1",
    "network.fetch": "L2",
    "desktop.screenshot": "L2",
    "desktop.control": "L2",
    "system.diagnostics": "L2",
    "email.send": "L3",
    "system.install": "L3",
    "install.run": "L3",
    "installer.fix": "L2",
    "package.inspect": "L1",
    "package.write": "L2",
    "archive.write": "L2",
    "test.run": "L2",
    "permission.update": "L1",
    "quality.gate": "L1",
    "system.settings": "L3",
    "system.config": "L3",
    "system_config": "L3",
    "registry.write": "L3",
    "scheduled_task.write": "L3",
    "startup.write": "L3",
    "security.bypass": "L4",
}


@dataclass
class PreflightResult:
    allowed: bool
    risk_level: str
    blocking_type: str
    reason: str
    unlock_path: str
    details: dict[str, object]


def is_windows_admin() -> bool:
    if platform.system().lower() != "windows":
        return os.geteuid() == 0 if hasattr(os, "geteuid") else False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def highest_risk(actions: Iterable[str]) -> str:
    order = ["L0", "L1", "L2", "L3", "L4"]
    current = "L0"
    for action in actions:
        risk = RISK_BY_ACTION.get(action, "L2")
        if order.index(risk) > order.index(current):
            current = risk
    return current


def check_path(action: str, raw_path: str) -> tuple[bool, str]:
    path = Path(raw_path).expanduser()
    lowered = str(path).replace("/", "\\").lower()
    protected_prefixes = (
        "c:\\windows",
        "c:\\program files",
        "c:\\program files (x86)",
        "hkey_local_machine",
        "hklm\\",
    )
    protected = lowered.startswith(protected_prefixes)
    if action.endswith(".read"):
        if not path.exists():
            return False, f"path does not exist: {path}"
        if not os.access(path, os.R_OK):
            return False, f"current process cannot read path: {path}"
        return True, f"readable: {path}"
    if action.endswith(".write"):
        if protected:
            return False, f"protected system path requires explicit owner plan and OS-level confirmation: {path}"
        target = path if path.exists() and path.is_dir() else path.parent
        if not target.exists():
            return False, f"parent path does not exist: {target}"
        if not os.access(target, os.W_OK):
            return False, f"current process cannot write path: {target}"
        return True, f"writable parent: {target}"
    return True, f"no path check required: {path}"


def _requires_consent(action: str) -> bool:
    return action in {
        "file.write",
        "memory.add",
        "network.fetch",
        "desktop.screenshot",
        "desktop.control",
        "system.diagnostics",
        "email.send",
        "system.install",
        "install.run",
        "installer.fix",
        "package.write",
        "archive.write",
        "system.settings",
        "system.config",
        "system_config",
        "registry.write",
        "scheduled_task.write",
        "startup.write",
    }


def _owner_unlock_path() -> str:
    return (
        "主席可以选择：1）授权对应目录或动作；2）通过 Windows 开机密码/PIN、Windows Hello、UAC 或 Cevita 专用密码解锁；"
        "3）以管理员方式启动 Cevita Agent 或使用已授权的管理员执行器；4）先让 Cevita 生成 dry-run 报告，不修改系统。"
    )


def _high_risk_unlock_path() -> str:
    return (
        "执行前必须向主席展示动作、路径、影响、备份和恢复方式；随后使用主席当前物理确认、Windows PIN/Hello/UAC "
        "或 Cevita 专用密码确认。本机是主席的电脑时，不应提示“联系管理员”，而应说明当前卡在哪一层。"
    )


def preflight(
    actions: list[str],
    paths: list[str] | None = None,
    cevita_paths: CevitaPaths | None = None,
) -> PreflightResult:
    paths = paths or []
    admin = is_windows_admin()
    risk = highest_risk(actions)
    blocked: list[str] = []
    notes: list[str] = []
    grants: list[dict[str, object]] = []
    owner_status = owner_session_status(cevita_paths) if cevita_paths else {"active": False}

    if "security.bypass" in actions:
        blocked.append("security.bypass is never a supported automation capability")

    for action in actions:
        if cevita_paths and _requires_consent(action):
            if paths:
                for raw_path in paths:
                    consent = has_capability(cevita_paths, action, raw_path)
                    if consent.get("allowed"):
                        grants.append({"action": action, "path": raw_path, "grant": consent.get("grant")})
                    else:
                        if risk in {"L0", "L1"}:
                            notes.append(f"{action}: no explicit Cevita grant for {raw_path}, falling back to OS access check")
                        elif risk == "L2":
                            notes.append(f"{action}: diagnostic/control action needs user-visible evidence; no setting will be changed")
                        elif risk == "L3" and owner_status.get("active"):
                            notes.append(f"{action}: no explicit grant for {raw_path}, but active owner session can authorize current high-risk plan")
                        else:
                            blocked.append(f"{action}: no active Cevita grant for {raw_path}")
            else:
                consent = has_capability(cevita_paths, action)
                if consent.get("allowed"):
                    grants.append({"action": action, "grant": consent.get("grant")})
                elif risk == "L3" and owner_status.get("active"):
                    notes.append(f"{action}: no explicit grant, but active owner session can authorize current high-risk plan")
                elif risk == "L2":
                    notes.append(f"{action}: diagnostic/control action needs user-visible evidence; no setting will be changed")
                elif risk in {"L3"}:
                    blocked.append(f"{action}: no active Cevita grant")

        for raw_path in paths:
            ok, note = check_path(action, raw_path)
            notes.append(f"{action}: {note}")
            if not ok:
                blocked.append(note)

    if blocked:
        return PreflightResult(
            allowed=False,
            risk_level=risk,
            blocking_type="PERMISSION_BLOCKED",
            reason="; ".join(blocked),
            unlock_path=_owner_unlock_path(),
            details={
                "is_local_admin_process": admin,
                "owner_session": owner_status,
                "cevita_grants": grants,
                "actions": actions,
                "paths": paths,
                "notes": notes,
            },
        )

    if risk in {"L3", "L4"}:
        if risk == "L3" and cevita_paths and owner_status.get("active"):
            return PreflightResult(
                allowed=True,
                risk_level=risk,
                blocking_type="OWNER_SESSION_ACTIVE",
                reason="high-risk action is covered by active Cevita owner session; action still needs explicit user-visible plan before execution",
                unlock_path="owner session active; show action plan, backup/recovery route and execute only after current task confirmation",
                details={
                    "is_local_admin_process": admin,
                    "owner_session": owner_status,
                    "cevita_grants": grants,
                    "actions": actions,
                    "paths": paths,
                    "notes": notes,
                },
            )
        return PreflightResult(
            allowed=(risk != "L4"),
            risk_level=risk,
            blocking_type="CONFIRMATION_REQUIRED" if risk != "L4" else "UNSUPPORTED_CAPABILITY",
            reason="high-risk action requires current Chairman confirmation",
            unlock_path=_high_risk_unlock_path(),
            details={
                "is_local_admin_process": admin,
                "owner_session": owner_status,
                "cevita_grants": grants,
                "actions": actions,
                "paths": paths,
                "notes": notes,
            },
        )

    return PreflightResult(
        allowed=True,
        risk_level=risk,
        blocking_type="NONE",
        reason="preflight passed",
        unlock_path="no extra unlock required",
        details={
            "is_local_admin_process": admin,
            "owner_session": owner_status,
            "cevita_grants": grants,
            "actions": actions,
            "paths": paths,
            "notes": notes,
        },
    )


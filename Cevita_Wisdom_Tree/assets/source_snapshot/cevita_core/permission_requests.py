from __future__ import annotations

import json
import platform
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .auth import confirm_owner_session_locally, grant_capability, owner_session_status, unlock_owner_session
from .config import CevitaPaths
from .permissions import highest_risk, preflight
from .store import CevitaStore


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_iso(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def from_iso(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _request_store(paths: CevitaPaths) -> Path:
    return paths.permissions / "permission_requests.json"


def _load_requests(paths: CevitaPaths) -> dict[str, Any]:
    path = _request_store(paths)
    if not path.exists():
        return {"version": 1, "requests": []}
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        return payload if isinstance(payload, dict) else {"version": 1, "requests": []}
    except Exception:
        return {"version": 1, "requests": []}


def _save_requests(paths: CevitaPaths, payload: dict[str, Any]) -> None:
    paths.permissions.mkdir(parents=True, exist_ok=True)
    _request_store(paths).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8-sig",
        newline="\n",
    )


def _find_request(payload: dict[str, Any], request_id: str) -> dict[str, Any] | None:
    for item in payload.get("requests", []):
        if isinstance(item, dict) and item.get("request_id") == request_id:
            return item
    return None


def create_permission_request(
    paths: CevitaPaths,
    *,
    actions: list[str],
    target_paths: list[str] | None = None,
    purpose: str = "",
    requester: str = "cevita",
    minutes: int = 30,
) -> dict[str, Any]:
    target_paths = target_paths or []
    risk = highest_risk(actions)
    preflight_result = preflight(actions, paths=target_paths, cevita_paths=paths)
    now = utc_now()
    request = {
        "request_id": f"perm-{uuid.uuid4().hex[:12]}",
        "status": "pending",
        "actions": actions,
        "paths": target_paths,
        "purpose": purpose,
        "requester": requester,
        "risk_level": risk,
        "created_at": to_iso(now),
        "expires_at": to_iso(now + timedelta(minutes=minutes)),
        "preflight": preflight_result.__dict__,
        "decision": {},
    }
    payload = _load_requests(paths)
    payload.setdefault("requests", []).append(request)
    _save_requests(paths, payload)
    audit_id = CevitaStore(paths).write_audit(
        event="permission.request",
        action="permission.request",
        target=request["request_id"],
        risk_level=risk,
        result="pending",
        reason=purpose or "Cevita permission request created.",
        evidence=[*actions, *target_paths],
    )
    return {
        "ok": True,
        "request": request,
        "request_file": str(_request_store(paths)),
        "audit_id": audit_id,
        "next_steps": [
            f"Approve: cevita --home {paths.home} permission-approve --request-id {request['request_id']}",
            f"Deny: cevita --home {paths.home} permission-deny --request-id {request['request_id']} --reason <reason>",
        ],
    }


def permission_request_status(paths: CevitaPaths, *, request_id: str = "") -> dict[str, Any]:
    payload = _load_requests(paths)
    requests = [item for item in payload.get("requests", []) if isinstance(item, dict)]
    now = utc_now()
    changed = False
    for item in requests:
        if item.get("status") == "pending":
            try:
                if now >= from_iso(str(item.get("expires_at"))):
                    item["status"] = "expired"
                    item["updated_at"] = to_iso(now)
                    changed = True
            except Exception:
                pass
    if changed:
        _save_requests(paths, {"version": payload.get("version", 1), "requests": requests})
    if request_id:
        item = _find_request({"requests": requests}, request_id)
        return {"ok": bool(item), "request": item, "request_file": str(_request_store(paths))}
    return {
        "ok": True,
        "request_count": len(requests),
        "pending_count": sum(1 for item in requests if item.get("status") == "pending"),
        "approved_count": sum(1 for item in requests if item.get("status") == "approved"),
        "denied_count": sum(1 for item in requests if item.get("status") == "denied"),
        "expired_count": sum(1 for item in requests if item.get("status") == "expired"),
        "requests": requests,
        "request_file": str(_request_store(paths)),
    }


def approve_permission_request(
    paths: CevitaPaths,
    *,
    request_id: str,
    password: str = "",
    minutes: int = 60,
    note: str = "",
    local_confirmation: bool = False,
    confirmation_source: str = "local_physical_confirmation",
) -> dict[str, Any]:
    payload = _load_requests(paths)
    request = _find_request(payload, request_id)
    if not request:
        return {"ok": False, "reason": "request_not_found", "request_id": request_id}
    if request.get("status") != "pending":
        return {"ok": False, "reason": f"request_not_pending:{request.get('status')}", "request": request}
    try:
        if utc_now() >= from_iso(str(request.get("expires_at"))):
            request["status"] = "expired"
            request["updated_at"] = to_iso(utc_now())
            _save_requests(paths, payload)
            return {"ok": False, "reason": "request_expired", "request": request}
    except Exception:
        pass

    risk = str(request.get("risk_level", "L2"))
    if risk == "L4":
        return {
            "ok": False,
            "reason": "unsupported_high_risk_action",
            "unlock_path": "L4/security-bypass actions are not supported by Cevita permission requests.",
            "request": request,
        }
    session = owner_session_status(paths)
    if risk in {"L2", "L3", "L4"} and not session.get("active"):
        if not password:
            if local_confirmation and risk in {"L2", "L3"}:
                unlock = confirm_owner_session_locally(
                    paths,
                    minutes=minutes,
                    confirmation=confirmation_source,
                    note=note or f"approved permission request {request_id}",
                )
            else:
                return {
                    "ok": False,
                    "reason": "owner_confirmation_required",
                    "unlock_path": (
                        "Approve from an active Cevita owner session, provide the Cevita owner password, "
                        "or use an OS-native Windows Hello/PIN/UAC flow outside this CLI. "
                        "If no Cevita owner password has been initialized, the GUI prompt must use local confirmation "
                        "instead of asking for an unknown password."
                    ),
                    "request": request,
                    "owner_session": session,
                }
        else:
            unlock = unlock_owner_session(paths, password, minutes=minutes)
        if not unlock.get("ok"):
            return {"ok": False, "reason": "owner_confirmation_failed", "unlock": unlock, "request": request}

    grants: list[dict[str, Any]] = []
    actions = [str(item) for item in request.get("actions", [])]
    target_paths = [str(item) for item in request.get("paths", [])] or [str(paths.home)]
    for action in actions:
        for target in target_paths:
            grant = grant_capability(
                paths,
                capability=action,
                scope=target,
                risk=risk,
                minutes=minutes,
                note=note or f"approved permission request {request_id}",
            )
            grants.append(grant)
            if not grant.get("ok"):
                request["status"] = "approval_failed"
                request["updated_at"] = to_iso(utc_now())
                request["decision"] = {"grants": grants, "failed_grant": grant}
                _save_requests(paths, payload)
                return {"ok": False, "reason": "grant_failed", "grant": grant, "request": request}

    request["status"] = "approved"
    request["updated_at"] = to_iso(utc_now())
    request["decision"] = {
        "approved_at": request["updated_at"],
        "minutes": minutes,
        "note": note,
        "grants": grants,
    }
    _save_requests(paths, payload)
    audit_id = CevitaStore(paths).write_audit(
        event="permission.approve",
        action="permission.approve",
        target=request_id,
        risk_level=risk,
        result="approved",
        reason=note or "Permission request approved.",
        evidence=[grant.get("grant_id", "") for grant in grants],
    )
    return {"ok": True, "request": request, "grants": grants, "audit_id": audit_id}


def deny_permission_request(paths: CevitaPaths, *, request_id: str, reason: str = "") -> dict[str, Any]:
    payload = _load_requests(paths)
    request = _find_request(payload, request_id)
    if not request:
        return {"ok": False, "reason": "request_not_found", "request_id": request_id}
    if request.get("status") not in {"pending", "approval_failed"}:
        return {"ok": False, "reason": f"request_not_deniable:{request.get('status')}", "request": request}
    request["status"] = "denied"
    request["updated_at"] = to_iso(utc_now())
    request["decision"] = {"denied_at": request["updated_at"], "reason": reason}
    _save_requests(paths, payload)
    audit_id = CevitaStore(paths).write_audit(
        event="permission.deny",
        action="permission.deny",
        target=request_id,
        risk_level=str(request.get("risk_level", "L2")),
        result="denied",
        reason=reason or "Permission request denied.",
        evidence=[*request.get("actions", []), *request.get("paths", [])],
    )
    return {"ok": True, "request": request, "audit_id": audit_id}


def prompt_permission_request(
    paths: CevitaPaths,
    *,
    request_id: str,
    password: str = "",
    minutes: int = 60,
    no_gui: bool = False,
) -> dict[str, Any]:
    status = permission_request_status(paths, request_id=request_id)
    request = status.get("request")
    if not request:
        return {"ok": False, "reason": "request_not_found", "request_id": request_id}
    if no_gui:
        return {
            "ok": True,
            "shown": False,
            "mode": "no_gui",
            "request": request,
            "message": "GUI prompt skipped. Use permission-approve or permission-deny.",
        }
    try:
        import tkinter as tk
        from tkinter import messagebox, simpledialog

        root = tk.Tk()
        root.withdraw()
        text = (
            "Cevita permission request\n\n"
            f"Purpose: {request.get('purpose') or 'not specified'}\n"
            f"Risk: {request.get('risk_level')}\n"
            f"Actions: {', '.join(request.get('actions', []))}\n"
            f"Paths: {', '.join(request.get('paths', [])) or str(paths.home)}\n\n"
            "Allow this operation?"
        )
        approved = messagebox.askyesno("Cevita permission request", text)
        if not approved:
            root.destroy()
            denied = deny_permission_request(paths, request_id=request_id, reason="denied from GUI prompt")
            return {"ok": True, "shown": True, "decision": "denied", **denied}
        prompt_password = password
        risk = str(request.get("risk_level"))
        local_confirmation = False
        if risk in {"L2", "L3", "L4"} and not owner_session_status(paths).get("active"):
            if paths.owner_auth.exists():
                prompt_password = simpledialog.askstring("Cevita owner password", "Enter the Cevita owner password:", show="*") or ""
            elif risk == "L4":
                root.destroy()
                return {
                    "ok": False,
                    "shown": True,
                    "decision": "blocked",
                    "reason": "unsupported_high_risk_without_owner_password",
                    "request": request,
                    "message": "Cevita cannot approve L4/security-bypass actions from a simple GUI prompt.",
                }
            else:
                local_confirmation = True
        root.destroy()
        approved_result = approve_permission_request(
            paths,
            request_id=request_id,
            password=prompt_password,
            minutes=minutes,
            note="approved from GUI prompt",
            local_confirmation=local_confirmation,
            confirmation_source="local_gui_yes_no",
        )
        return {"ok": bool(approved_result.get("ok")), "shown": True, "decision": "approved", **approved_result}
    except Exception as exc:
        return {
            "ok": False,
            "shown": False,
            "mode": "gui_unavailable",
            "platform": platform.system(),
            "reason": str(exc),
            "request": request,
            "fallback": "Use permission-approve or permission-deny from CLI/MCP.",
        }

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .config import CevitaPaths


PBKDF2_ITERATIONS = 240_000


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def to_iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def from_iso(text: str) -> datetime:
    return datetime.fromisoformat(text)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text.encode("ascii"))


def hash_password(password: str, salt: bytes | None = None) -> dict[str, Any]:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return {"salt": _b64(salt), "hash": _b64(digest), "iterations": PBKDF2_ITERATIONS}


def verify_password(password: str, record: dict[str, Any]) -> bool:
    salt = _unb64(record["salt"])
    expected = _unb64(record["hash"])
    iterations = int(record.get("iterations", PBKDF2_ITERATIONS))
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def init_owner_password(paths: CevitaPaths, password: str, overwrite: bool = False) -> dict[str, Any]:
    paths.permissions.mkdir(parents=True, exist_ok=True)
    if paths.owner_auth.exists() and not overwrite:
        return {"ok": False, "reason": "owner password already initialized", "path": str(paths.owner_auth)}
    payload = {
        "version": 1,
        "created_at": to_iso(now_utc()),
        "password_hash": hash_password(password),
    }
    paths.owner_auth.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(paths.owner_auth)}


def unlock_owner_session(paths: CevitaPaths, password: str, minutes: int = 60) -> dict[str, Any]:
    if not paths.owner_auth.exists():
        return {"ok": False, "reason": "owner password not initialized"}
    payload = json.loads(paths.owner_auth.read_text(encoding="utf-8"))
    if not verify_password(password, payload["password_hash"]):
        return {"ok": False, "reason": "invalid Cevita owner password"}
    session = {
        "session_id": f"owner-{uuid.uuid4().hex[:12]}",
        "created_at": to_iso(now_utc()),
        "expires_at": to_iso(now_utc() + timedelta(minutes=minutes)),
        "confirmation": "cevita_owner_password",
    }
    paths.owner_session.write_text(json.dumps(session, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, **session}


def confirm_owner_session_locally(
    paths: CevitaPaths,
    *,
    minutes: int = 60,
    confirmation: str = "local_physical_confirmation",
    note: str = "",
) -> dict[str, Any]:
    """Create a short owner session from local OS/GUI confirmation.

    This is intentionally not a password bypass. It is for test/commercial installer
    flows where the local user has already clicked an explicit Cevita allow dialog,
    but no dedicated Cevita owner password has been initialized yet.
    """

    paths.permissions.mkdir(parents=True, exist_ok=True)
    session = {
        "session_id": f"owner-{uuid.uuid4().hex[:12]}",
        "created_at": to_iso(now_utc()),
        "expires_at": to_iso(now_utc() + timedelta(minutes=minutes)),
        "confirmation": confirmation,
        "note": note,
        "password_used": False,
    }
    paths.owner_session.write_text(json.dumps(session, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, **session}


def owner_session_status(paths: CevitaPaths) -> dict[str, Any]:
    if not paths.owner_session.exists():
        return {"active": False, "reason": "no owner session"}
    try:
        session = json.loads(paths.owner_session.read_text(encoding="utf-8"))
        expires_at = from_iso(session["expires_at"])
    except Exception as exc:
        return {"active": False, "reason": f"invalid owner session: {exc}"}
    active = now_utc() < expires_at
    return {"active": active, **session, "reason": "active" if active else "expired"}


def revoke_owner_session(paths: CevitaPaths) -> dict[str, Any]:
    if paths.owner_session.exists():
        paths.owner_session.unlink()
    return {"ok": True, "active": False}


def _load_consents(paths: CevitaPaths) -> dict[str, Any]:
    if not paths.consent_store.exists():
        return {"version": 1, "grants": []}
    return json.loads(paths.consent_store.read_text(encoding="utf-8"))


def _save_consents(paths: CevitaPaths, data: dict[str, Any]) -> None:
    paths.permissions.mkdir(parents=True, exist_ok=True)
    paths.consent_store.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def grant_capability(
    paths: CevitaPaths,
    capability: str,
    scope: str,
    risk: str = "L1",
    minutes: int | None = None,
    note: str = "",
) -> dict[str, Any]:
    status = owner_session_status(paths)
    if risk in {"L2", "L3"} and not status.get("active"):
        return {
            "ok": False,
            "reason": "owner session required for this grant",
            "unlock_path": "run cevita auth-unlock with the Cevita owner password, then grant again",
            "owner_session": status,
        }
    data = _load_consents(paths)
    now = now_utc()
    expires_at = to_iso(now + timedelta(minutes=minutes)) if minutes else None
    grant = {
        "grant_id": f"grant-{uuid.uuid4().hex[:12]}",
        "capability": capability,
        "scope": str(Path(scope).expanduser()),
        "risk": risk,
        "created_at": to_iso(now),
        "expires_at": expires_at,
        "note": note,
        "status": "active",
    }
    data.setdefault("grants", []).append(grant)
    _save_consents(paths, data)
    return {"ok": True, **grant}


def list_capabilities(paths: CevitaPaths) -> dict[str, Any]:
    data = _load_consents(paths)
    return {"owner_session": owner_session_status(paths), "grants": data.get("grants", [])}


def revoke_capability(paths: CevitaPaths, grant_id: str) -> dict[str, Any]:
    data = _load_consents(paths)
    found = False
    for grant in data.get("grants", []):
        if grant.get("grant_id") == grant_id:
            grant["status"] = "revoked"
            grant["revoked_at"] = to_iso(now_utc())
            found = True
            break
    _save_consents(paths, data)
    return {"ok": found, "grant_id": grant_id}


def has_capability(paths: CevitaPaths, capability: str, target_path: str | None = None) -> dict[str, Any]:
    data = _load_consents(paths)
    now = now_utc()
    target = Path(target_path).expanduser().resolve() if target_path else None
    for grant in data.get("grants", []):
        if grant.get("status") != "active":
            continue
        if grant.get("capability") != capability:
            continue
        expires_at = grant.get("expires_at")
        if expires_at and now >= from_iso(expires_at):
            continue
        if target is not None:
            try:
                scope = Path(grant["scope"]).expanduser().resolve()
                if not (target == scope or scope in target.parents):
                    continue
            except Exception:
                continue
        return {"allowed": True, "grant": grant}
    return {"allowed": False, "reason": "no active matching capability grant"}


from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .config import CevitaPaths
from .store import MemoryRecord, CevitaStore


ALLOWED_TEXT_EXTENSIONS = {
    ".bat",
    ".cmd",
    ".csv",
    ".css",
    ".htm",
    ".html",
    ".ini",
    ".js",
    ".json",
    ".jsonl",
    ".jsx",
    ".log",
    ".md",
    ".ps1",
    ".py",
    ".rtf",
    ".sh",
    ".toml",
    ".ts",
    ".tsx",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}

SENSITIVE_NAME_MARKERS = {
    ".env",
    "api_key",
    "apikey",
    "auth_token",
    "certificate",
    "cookie",
    "credential",
    "id_rsa",
    "idcard",
    "keychain",
    "mnemonic",
    "passport",
    "password",
    "passwd",
    "private_key",
    "recovery",
    "secret",
    "seed",
    "session",
    "token",
    "wallet",
    "密码",
    "护照",
    "密钥",
    "私钥",
    "证件",
    "身份证",
}

SENSITIVE_EXTENSIONS = {".cer", ".crt", ".der", ".key", ".p12", ".pem", ".pfx"}

PREFERENCE_MARKERS = [
    "必须",
    "不要",
    "以后",
    "记住",
    "习惯",
    "自检",
    "质量门",
    "宋体",
    "SimSun",
    "Times New Roman",
    "页边距",
    "能力进化体",
    "Cevita",
    "PPT",
    "Word",
    "WPS",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _consent_file(paths: CevitaPaths) -> Path:
    return paths.permissions / "onboarding_consent.json"


def _profile_json(paths: CevitaPaths) -> Path:
    return paths.index / "onboarding_profile.json"


def _profile_md(paths: CevitaPaths) -> Path:
    return paths.index / "onboarding_profile.md"


def _sources_file(paths: CevitaPaths) -> Path:
    return paths.index / "onboarding_sources.jsonl"


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        return payload if isinstance(payload, dict) else {}
    except json.JSONDecodeError:
        return {}


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8-sig", newline="\n")


def create_onboarding_consent(
    paths: CevitaPaths,
    *,
    purpose: str,
    scopes: list[str] | None = None,
    expires_hours: int = 24,
    max_files: int = 200,
    max_total_bytes: int = 5_000_000,
) -> dict[str, Any]:
    """Create an explicit local onboarding consent request.

    The token is returned once for the owner/user to approve the import step.
    Cevita stores only the token hash.
    """

    store = CevitaStore(paths)
    store.init()
    request_id = f"onboard-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    token = f"CEVITA-ONBOARD-{secrets.token_urlsafe(18)}"
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=max(1, int(expires_hours)))
    payload = {
        "version": 1,
        "product": "Cevita",
        "request_id": request_id,
        "status": "pending",
        "purpose": purpose.strip() or "Build a local user habit and work-context profile for Cevita.",
        "scopes": scopes or ["history_import"],
        "created_at": now.isoformat(timespec="seconds"),
        "expires_at": expires_at.isoformat(timespec="seconds"),
        "token_hash": _hash_token(token),
        "limits": {
            "max_files": int(max_files),
            "max_total_bytes": int(max_total_bytes),
            "content_requires_token": True,
            "uncontrolled_background_scan": False,
        },
        "privacy_boundary": [
            "No content is read until onboarding-import receives the returned confirmation token.",
            "Only explicit roots passed by the user are scanned.",
            "Sensitive filenames and secret-like extensions are skipped.",
            "Imported evidence stays in the local Cevita runtime.",
        ],
    }
    _write_json(_consent_file(paths), payload)
    audit_id = store.write_audit(
        event="onboarding.consent_request",
        action="privacy.consent",
        target=str(_consent_file(paths)),
        risk_level="L1",
        result="pending",
        reason="Cevita onboarding import requires explicit owner confirmation token",
        evidence=[request_id],
    )
    return {
        "ok": True,
        "request": {key: value for key, value in payload.items() if key != "token_hash"},
        "confirmation_token": token,
        "consent_file": str(_consent_file(paths)),
        "audit_id": audit_id,
    }


def _verify_consent(paths: CevitaPaths, token: str) -> tuple[bool, str, dict[str, Any]]:
    payload = _read_json(_consent_file(paths))
    if not payload:
        return False, "missing_consent_request", {}
    if payload.get("status") not in {"pending", "approved", "used"}:
        return False, f"invalid_status:{payload.get('status')}", payload
    if not token or _hash_token(token) != payload.get("token_hash"):
        return False, "token_mismatch", payload
    try:
        expires_at = datetime.fromisoformat(str(payload.get("expires_at")))
    except ValueError:
        return False, "invalid_expiry", payload
    if expires_at < datetime.now(timezone.utc):
        return False, "expired", payload
    return True, "ok", payload


def _is_sensitive(path: Path) -> bool:
    name = path.name.lower()
    suffix = path.suffix.lower()
    if suffix in SENSITIVE_EXTENSIONS:
        return True
    return any(marker.lower() in name for marker in SENSITIVE_NAME_MARKERS)


def _looks_binary(sample: bytes) -> bool:
    return b"\x00" in sample


def _read_text_limited(path: Path, max_bytes: int) -> tuple[str, str]:
    data = path.read_bytes()[:max_bytes]
    if _looks_binary(data):
        return "", "binary"
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return data.decode(encoding, errors="strict"), encoding
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace"), "utf-8-replace"


def _candidate_files(
    roots: list[str],
    *,
    max_files: int,
    max_bytes_per_file: int,
    allowed_extensions: set[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    allowed = allowed_extensions or ALLOWED_TEXT_EXTENSIONS
    candidates: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for root_text in roots:
        root = Path(root_text).expanduser()
        if not root.exists():
            skipped.append({"path": str(root), "reason": "root_missing"})
            continue
        files = [root] if root.is_file() else root.rglob("*")
        for item in files:
            try:
                if len(candidates) >= max_files:
                    return candidates, skipped
                if not item.is_file() or item.is_symlink():
                    continue
                suffix = item.suffix.lower()
                if suffix not in allowed:
                    skipped.append({"path": str(item), "reason": "extension_not_allowed"})
                    continue
                if _is_sensitive(item):
                    skipped.append({"path": str(item), "reason": "sensitive_name"})
                    continue
                size = item.stat().st_size
                if size <= 0:
                    skipped.append({"path": str(item), "reason": "empty"})
                    continue
                if size > max_bytes_per_file:
                    skipped.append({"path": str(item), "reason": "too_large", "size": size})
                    continue
                candidates.append({"path": str(item.resolve()), "size": size, "suffix": suffix})
            except OSError as exc:
                skipped.append({"path": str(item), "reason": "os_error", "error": str(exc)})
    return candidates, skipped


def _top_terms(texts: list[str], limit: int = 40) -> list[dict[str, Any]]:
    words: list[str] = []
    for text in texts:
        words.extend(re.findall(r"[A-Za-z][A-Za-z0-9_+\-]{2,}|[\u4e00-\u9fff]{2,}", text))
    stop = {
        "the",
        "and",
        "for",
        "with",
        "this",
        "that",
        "from",
        "json",
        "true",
        "false",
        "null",
    }
    counter = Counter(word for word in words if word.lower() not in stop)
    return [{"term": term, "count": count} for term, count in counter.most_common(limit)]


def _preference_lines(text: str, limit: int = 80) -> list[str]:
    lines: list[str] = []
    for raw in text.splitlines():
        line = re.sub(r"\s+", " ", raw).strip()
        if not line or len(line) < 8:
            continue
        if any(marker in line for marker in PREFERENCE_MARKERS):
            lines.append(line[:240])
        if len(lines) >= limit:
            break
    return lines


def _classify_profile(texts: list[str]) -> dict[str, Any]:
    joined = "\n".join(texts)
    lower = joined.lower()
    signals = {
        "cevita": joined.count("Cevita") + joined.count("能力进化体"),
        "file_quality": sum(joined.count(term) for term in ["自检", "质量门", "PPT", "Word", "WPS", "排版"]),
        "business": sum(joined.count(term) for term in ["协会", "新能源", "Pakistan", "LCC", "EGO", "客户", "投资"]),
        "software": sum(lower.count(term) for term in ["python", "codex", "mcp", "cli", "plugin", "api", "github"]),
        "privacy": sum(joined.count(term) for term in ["隐私", "权限", "授权", "密码", "安全", "license", "activation"]),
    }
    active = [key for key, value in signals.items() if value > 0]
    return {"signals": signals, "active_domains": active}


def import_onboarding_history(
    paths: CevitaPaths,
    *,
    roots: list[str],
    consent_token: str | None = None,
    project: str = "user-profile",
    max_files: int = 200,
    max_bytes_per_file: int = 120_000,
    max_total_bytes: int = 5_000_000,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Import explicit local text roots into a Cevita user profile.

    dry_run never reads file content. Non-dry-run requires a consent token.
    """

    if not roots:
        raise ValueError("roots are required")
    store = CevitaStore(paths)
    store.init()
    candidates, skipped = _candidate_files(
        roots,
        max_files=max_files,
        max_bytes_per_file=max_bytes_per_file,
    )
    total_candidate_bytes = sum(int(item.get("size", 0)) for item in candidates)
    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "content_read": False,
            "candidate_count": len(candidates),
            "candidate_bytes": total_candidate_bytes,
            "candidates": candidates[:30],
            "skipped_count": len(skipped),
            "skipped_preview": skipped[:30],
            "requires_consent_token_for_import": True,
        }

    consent_ok, reason, consent_payload = _verify_consent(paths, consent_token or "")
    if not consent_ok:
        audit_id = store.write_audit(
            event="onboarding.import_blocked",
            action="privacy.consent",
            target=";".join(roots),
            risk_level="L2",
            result="blocked",
            reason=reason,
            evidence=[],
        )
        return {"ok": False, "reason": reason, "audit_id": audit_id, "content_read": False}
    limit_total = min(max_total_bytes, int(consent_payload.get("limits", {}).get("max_total_bytes", max_total_bytes)))

    imported: list[dict[str, Any]] = []
    texts: list[str] = []
    preference_evidence: list[str] = []
    consumed = 0
    for candidate in candidates:
        size = int(candidate.get("size", 0))
        if consumed + size > limit_total:
            skipped.append({"path": candidate["path"], "reason": "total_limit_reached", "size": size})
            continue
        path = Path(candidate["path"])
        try:
            text, encoding = _read_text_limited(path, max_bytes_per_file)
            if not text:
                skipped.append({"path": str(path), "reason": encoding})
                continue
            consumed += min(size, max_bytes_per_file)
            texts.append(text)
            preference_evidence.extend(_preference_lines(text, limit=20))
            imported.append(
                {
                    "path": str(path),
                    "size": size,
                    "encoding": encoding,
                    "sha256": hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest(),
                }
            )
        except OSError as exc:
            skipped.append({"path": str(path), "reason": "read_error", "error": str(exc)})

    profile = {
        "version": 1,
        "product": "Cevita",
        "profile_id": f"profile-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}",
        "project": project,
        "created_at": utc_now(),
        "consent_request_id": consent_payload.get("request_id"),
        "roots": roots,
        "imported_count": len(imported),
        "skipped_count": len(skipped),
        "imported_bytes": consumed,
        "top_terms": _top_terms(texts),
        "preference_evidence": preference_evidence[:80],
        "classification": _classify_profile(texts),
        "privacy_boundary": {
            "content_stays_local": True,
            "sensitive_files_skipped": True,
            "uncontrolled_background_scan": False,
            "source_paths_recorded": True,
        },
    }

    _write_json(_profile_json(paths), profile)
    md_lines = [
        "# Cevita Onboarding Profile",
        "",
        f"- Profile ID: `{profile['profile_id']}`",
        f"- Project: `{project}`",
        f"- Imported files: {len(imported)}",
        f"- Skipped files: {len(skipped)}",
        f"- Imported bytes: {consumed}",
        "",
        "## Active Domains",
        "",
        ", ".join(profile["classification"]["active_domains"]) or "(none detected)",
        "",
        "## Top Terms",
        "",
        ", ".join(item["term"] for item in profile["top_terms"][:30]),
        "",
        "## Preference Evidence",
        "",
    ]
    md_lines.extend(f"- {line}" for line in profile["preference_evidence"][:40])
    _profile_md(paths).write_text("\n".join(md_lines) + "\n", encoding="utf-8-sig", newline="\n")

    batch_id = profile["profile_id"]
    with _sources_file(paths).open("a", encoding="utf-8", newline="\n") as handle:
        for item in imported:
            handle.write(json.dumps({"batch_id": batch_id, **item}, ensure_ascii=False) + "\n")

    summary = (
        f"Cevita onboarding imported {len(imported)} local text files for project {project}. "
        f"Active domains: {', '.join(profile['classification']['active_domains']) or 'none'}. "
        f"Profile: {_profile_md(paths)}"
    )
    fact_id = store.add_memory(
        MemoryRecord(
            type="fact",
            project=project,
            text=summary,
            source="onboarding-import",
            confidence=0.86,
            metadata={"profile_json": str(_profile_json(paths)), "profile_md": str(_profile_md(paths))},
        )
    )
    lesson_id = store.add_memory(
        MemoryRecord(
            type="lesson",
            project=project,
            text=(
                "Cevita should use the local onboarding profile before answering this user's future tasks: "
                + "; ".join(profile["preference_evidence"][:8])
            ),
            source="onboarding-import",
            confidence=0.82,
            metadata={"profile_id": profile["profile_id"], "top_terms": profile["top_terms"][:20]},
        )
    )
    audit_id = store.write_audit(
        event="onboarding.import",
        action="memory.add",
        target=str(_profile_json(paths)),
        risk_level="L2",
        result="ok",
        reason="owner-confirmed local onboarding import completed",
        evidence=[fact_id, lesson_id, str(_profile_md(paths))],
    )

    consent_payload["status"] = "used"
    consent_payload["used_at"] = utc_now()
    consent_payload["last_profile_id"] = profile["profile_id"]
    _write_json(_consent_file(paths), consent_payload)

    return {
        "ok": True,
        "dry_run": False,
        "content_read": True,
        "profile": profile,
        "profile_json": str(_profile_json(paths)),
        "profile_md": str(_profile_md(paths)),
        "sources_file": str(_sources_file(paths)),
        "imported_preview": imported[:20],
        "skipped_count": len(skipped),
        "skipped_preview": skipped[:30],
        "fact_id": fact_id,
        "lesson_id": lesson_id,
        "audit_id": audit_id,
    }

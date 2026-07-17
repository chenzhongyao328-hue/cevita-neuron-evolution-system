from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .config import CevitaPaths


SENSITIVE_KEYWORDS = [
    "password",
    "passwd",
    "passcode",
    "secret",
    "token",
    "apikey",
    "api_key",
    "private_key",
    "bank",
    "banking",
    "payment",
    "pay",
    "wallet",
    "wechat",
    "weixin",
    "email",
    "mail",
    "chat",
    "message",
    "browser",
    "cookie",
    "screenshot",
    "screen",
    "密码",
    "口令",
    "密钥",
    "银行",
    "支付",
    "钱包",
    "微信",
    "聊天",
    "邮件",
    "邮箱",
    "浏览器",
    "截图",
    "屏幕",
]


DEFAULT_POLICY: dict[str, Any] = {
    "version": 2,
    "product": "Cevita",
    "mode": "privacy_safe_resident",
    "resident_enabled": True,
    "codex_follow_consent": False,
    "local_only": True,
    "default_capture": {
        "heartbeat": True,
        "project_path_metadata": True,
        "file_metadata_only": True,
        "codex_task_metadata": True,
        "quality_gate_reports": True,
        "memory_tree_snapshot": True,
        "file_content": False,
        "screen_capture": False,
        "browser_content": False,
        "email_body": False,
        "chat_content": False,
        "wechat_content": False,
        "passwords_or_payment_data": False,
        "network_upload": False,
    },
    "local_compute": {
        "token_free_local_growth": True,
        "cpu_resident_always": True,
        "cpu_indexing": True,
        "idle_learning_enabled": True,
        "gpu_idle_learning_allowed": False,
        "gpu_detected_only": True,
        "gpu_backend_active": False,
        "gpu_indexing_when_available": False,
        "mode": "cpu_resident_with_optional_idle_gpu",
        "idle_policy": {
            "enabled": True,
            "min_idle_seconds": 600,
            "resident_interval_seconds": 900,
            "gpu_cycle_interval_seconds": 3600,
            "require_ac_power": False,
            "max_gpu_utilization_percent": 25,
            "max_gpu_temperature_c": 78,
        },
        "truth_boundary": "Uses local CPU by default for metadata indexing, rules, scoring and wisdom-tree growth. GPU is only used when owner consent, idle-state checks and a real local backend are all present.",
    },
    "blocked_categories": [
        "passwords",
        "banking",
        "payment",
        "private_chat",
        "browser_content",
        "screenshots",
        "email_body",
        "wechat_content",
        "arbitrary_file_content",
    ],
    "allowed_exports": {
        "manual_user_export_only": True,
        "authorized_files_only": True,
        "resident_background_upload": False,
    },
    "authorized_roots": [],
    "blocked_path_keywords": SENSITIVE_KEYWORDS,
    "consent": {
        "codex_follow_learning": {
            "allowed": False,
            "asked_at": "",
            "answered_at": "",
            "scope": "When Codex is running, Cevita may record local task metadata, quality-gate evidence, corrections and memory-tree growth. Private content remains blocked.",
        },
        "idle_gpu_learning": {
            "allowed": False,
            "asked_at": "",
            "answered_at": "",
            "scope": "When the computer is idle, Cevita may use an explicitly installed local GPU backend for token-free local learning. Private content remains blocked and uploads remain disabled.",
        }
    },
}


def load_privacy_policy(paths: CevitaPaths) -> dict[str, Any]:
    paths.permissions.mkdir(parents=True, exist_ok=True)
    if not paths.resident_policy.exists():
        save_privacy_policy(paths, DEFAULT_POLICY)
    try:
        policy = json.loads(paths.resident_policy.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError:
        policy = dict(DEFAULT_POLICY)
        save_privacy_policy(paths, policy)
    merged = dict(DEFAULT_POLICY)
    merged.update(policy)
    if isinstance(policy.get("default_capture"), dict):
        capture = dict(DEFAULT_POLICY["default_capture"])
        capture.update(policy["default_capture"])
        merged["default_capture"] = capture
    if isinstance(policy.get("consent"), dict):
        consent = dict(DEFAULT_POLICY["consent"])
        consent.update(policy["consent"])
        merged["consent"] = consent
    if isinstance(policy.get("local_compute"), dict):
        compute = dict(DEFAULT_POLICY["local_compute"])
        compute.update(policy["local_compute"])
        if isinstance(policy["local_compute"].get("idle_policy"), dict):
            idle = dict(DEFAULT_POLICY["local_compute"]["idle_policy"])
            idle.update(policy["local_compute"]["idle_policy"])
            compute["idle_policy"] = idle
        compute["cpu_resident_always"] = True
        compute["cpu_indexing"] = True
        compute["gpu_idle_learning_allowed"] = bool(compute.get("gpu_idle_learning_allowed", False))
        compute["gpu_backend_active"] = bool(compute.get("gpu_backend_active", False))
        compute["gpu_detected_only"] = not compute["gpu_backend_active"]
        compute["gpu_indexing_when_available"] = bool(compute.get("gpu_idle_learning_allowed", False))
        compute["mode"] = "cpu_resident_with_optional_idle_gpu"
        compute["truth_boundary"] = DEFAULT_POLICY["local_compute"]["truth_boundary"]
        merged["local_compute"] = compute
    return merged


def save_privacy_policy(paths: CevitaPaths, policy: dict[str, Any]) -> None:
    paths.resident_policy.parent.mkdir(parents=True, exist_ok=True)
    paths.resident_policy.write_text(
        json.dumps(policy, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def set_codex_follow_consent(paths: CevitaPaths, *, allowed: bool, answered_at: str) -> dict[str, Any]:
    policy = load_privacy_policy(paths)
    policy["codex_follow_consent"] = bool(allowed)
    consent = dict(policy.get("consent", {}))
    codex_consent = dict(consent.get("codex_follow_learning", {}))
    codex_consent.update(
        {
            "allowed": bool(allowed),
            "answered_at": answered_at,
            "scope": "When Codex is running, Cevita may record local task metadata, quality-gate evidence, corrections and memory-tree growth. Private content remains blocked.",
        }
    )
    if not codex_consent.get("asked_at"):
        codex_consent["asked_at"] = answered_at
    consent["codex_follow_learning"] = codex_consent
    policy["consent"] = consent
    save_privacy_policy(paths, policy)
    return policy


def set_idle_gpu_learning_consent(paths: CevitaPaths, *, allowed: bool, answered_at: str) -> dict[str, Any]:
    policy = load_privacy_policy(paths)
    compute = dict(policy.get("local_compute", {}))
    compute["gpu_idle_learning_allowed"] = bool(allowed)
    compute["gpu_indexing_when_available"] = bool(allowed)
    compute["gpu_backend_active"] = False
    compute["gpu_detected_only"] = True
    policy["local_compute"] = compute
    consent = dict(policy.get("consent", {}))
    gpu_consent = dict(consent.get("idle_gpu_learning", {}))
    gpu_consent.update(
        {
            "allowed": bool(allowed),
            "answered_at": answered_at,
            "scope": "When the computer is idle, Cevita may use an explicitly installed local GPU backend for token-free local learning. Private content remains blocked and uploads remain disabled.",
        }
    )
    if not gpu_consent.get("asked_at"):
        gpu_consent["asked_at"] = answered_at
    consent["idle_gpu_learning"] = gpu_consent
    policy["consent"] = consent
    save_privacy_policy(paths, policy)
    return policy


def _normalized_text(value: str) -> str:
    return re.sub(r"[\s._-]+", "", value.lower())


def classify_path(path: str | Path, policy: dict[str, Any] | None = None) -> dict[str, Any]:
    policy = policy or DEFAULT_POLICY
    raw = str(path)
    normalized = _normalized_text(raw)
    hits = [
        keyword
        for keyword in policy.get("blocked_path_keywords", SENSITIVE_KEYWORDS)
        if _normalized_text(str(keyword)) in normalized
    ]
    return {
        "path": raw,
        "allowed": not hits,
        "blocked": bool(hits),
        "reason": "sensitive_path_keyword" if hits else "metadata_allowed",
        "matched_keywords": hits[:8],
    }


def can_capture_file_metadata(path: str | Path, policy: dict[str, Any] | None = None) -> bool:
    policy = policy or DEFAULT_POLICY
    if not policy.get("default_capture", {}).get("file_metadata_only", True):
        return False
    return bool(classify_path(path, policy)["allowed"])


def can_read_file_content(path: str | Path, policy: dict[str, Any] | None = None, *, explicit_authorized: bool = False) -> bool:
    policy = policy or DEFAULT_POLICY
    if not explicit_authorized:
        return False
    if not policy.get("default_capture", {}).get("file_content", False):
        return False
    return bool(classify_path(path, policy)["allowed"])


def privacy_status(paths: CevitaPaths) -> dict[str, Any]:
    policy = load_privacy_policy(paths)
    return {
        "ok": True,
        "policy_file": str(paths.resident_policy),
        "resident_enabled": bool(policy.get("resident_enabled")),
        "codex_follow_consent": bool(policy.get("codex_follow_consent")),
        "local_only": bool(policy.get("local_only")),
        "consent": policy.get("consent", {}),
        "default_capture": policy.get("default_capture", {}),
        "local_compute": policy.get("local_compute", {}),
        "blocked_categories": policy.get("blocked_categories", []),
        "allowed_exports": policy.get("allowed_exports", {}),
        "safety_boundary": [
            "Cevita Resident stores local metadata by default, not passwords or private content.",
            "File content import requires explicit owner consent and scoped roots.",
            "Background network upload is disabled by policy.",
            "Local CPU use is active for token-free metadata indexing, rules, scoring and tree growth.",
            "GPU is optional and can run only when owner consent, idle-state checks and a real local backend are all present.",
        ],
    }

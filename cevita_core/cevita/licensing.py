from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import platform
import secrets
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

from . import __version__
from .config import CevitaPaths


PRODUCT = "Cevita"
LICENSE_VERSION = 1
POLICY_VERSION = 1
COMMERCIAL_LEDGER_VERSION = 1
DEV_SECRET = "Cevita-0.3.x-dev-license-secret-not-production"
RS256_ALGORITHM = "rs256-pkcs1-v1_5"
DEV_HMAC_ALGORITHM = "hmac-sha256-dev"
SHA256_DER_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")

TRUSTED_PUBLIC_KEYS: dict[str, dict[str, str]] = {
    "cevita-offline-rsa-20260620": {
        "algorithm": RS256_ALGORITHM,
        "n": "oK1GVVKZXvF91gSM0eCyWh3IAKrz8-HgRQqN6L5dza2-tFwMuG5TsKSbM-QcsCQCnT687x_9PC3Zt0Wbb5LvkDcKrvVdheGjxoe8_C7aYlLGO-q7T7YMBWVRASm35WlScLcb_0EfidwN-N9KT_2e0Eeu_o-A5XHdxb8RPm0jNx6UYUHeNVaCUV-YsdBjMW_wWw3pSJqK9ZC00v9ko3ntPJYgJFM2WYYA6s7GB1dQ0tNa-v2GhUlQfWEhXG1GHdKJYeXqMWZBDtX_RIfFWR_AgTwoZS6ZL_tZ78ikSIKuHveeXVbiNBsRcO85A-KlwSQd6gN2Ipq6BxxYJr5-jCGktQ",
        "e": "AQAB",
    }
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _canonical(payload: dict[str, Any]) -> bytes:
    clean = {key: value for key, value in payload.items() if key != "signature"}
    return json.dumps(clean, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + padding).encode("ascii"))


def _int_from_b64url(text: str) -> int:
    return int.from_bytes(_b64url_decode(text), "big")


def _secret() -> bytes:
    return os.environ.get("CEVITA_LICENSE_SECRET", DEV_SECRET).encode("utf-8")


def _sign_hmac_dev(payload: dict[str, Any]) -> str:
    digest = hmac.new(_secret(), _canonical(payload), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def _rsa_emsa_pkcs1_v1_5(message: bytes, key_bytes: int) -> bytes:
    digest_info = SHA256_DER_PREFIX + hashlib.sha256(message).digest()
    if key_bytes < len(digest_info) + 11:
        raise ValueError("RSA key is too short for SHA-256 PKCS#1 v1.5 signature")
    return b"\x00\x01" + (b"\xff" * (key_bytes - len(digest_info) - 3)) + b"\x00" + digest_info


def _sign_rs256(payload: dict[str, Any], private_key: dict[str, Any]) -> str:
    key_data = private_key.get("private_key", private_key)
    n = _int_from_b64url(str(key_data["n"]))
    d = _int_from_b64url(str(key_data["d"]))
    key_bytes = (n.bit_length() + 7) // 8
    encoded = _rsa_emsa_pkcs1_v1_5(_canonical(payload), key_bytes)
    signature_int = pow(int.from_bytes(encoded, "big"), d, n)
    return _b64url_encode(signature_int.to_bytes(key_bytes, "big"))


def _verify_rs256(payload: dict[str, Any], public_key: dict[str, str]) -> bool:
    signature = str(payload.get("signature", ""))
    if not signature:
        return False
    n = _int_from_b64url(str(public_key["n"]))
    e = _int_from_b64url(str(public_key["e"]))
    key_bytes = (n.bit_length() + 7) // 8
    try:
        signature_int = int.from_bytes(_b64url_decode(signature), "big")
        decoded = pow(signature_int, e, n).to_bytes(key_bytes, "big")
        expected = _rsa_emsa_pkcs1_v1_5(_canonical(payload), key_bytes)
        return hmac.compare_digest(decoded, expected)
    except Exception:
        return False


def _constant_time_equal(left: str, right: str) -> bool:
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))


def _load_private_key(path: str | os.PathLike[str]) -> dict[str, Any]:
    key_path = Path(path).expanduser()
    return json.loads(key_path.read_text(encoding="utf-8-sig"))


def _read_json_file(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return default
    try:
        loaded = json.loads(path.read_text(encoding="utf-8-sig"))
        return loaded if isinstance(loaded, dict) else default
    except Exception:
        return default


def _write_json_file(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8-sig", newline="\n")


def _policy_hash(payload: dict[str, Any]) -> str:
    runtime_keys = {
        "policy_hash",
        "env_require_license",
        "effective_require_license",
        "effective_enforcement",
        "policy_hash_valid",
    }
    clean = {key: value for key, value in payload.items() if key not in runtime_keys}
    text = json.dumps(clean, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(f"{PRODUCT}|license-policy-v1|{text}".encode("utf-8")).hexdigest()


def default_license_policy(paths: CevitaPaths) -> dict[str, Any]:
    env_required = os.environ.get("CEVITA_REQUIRE_LICENSE") == "1"
    fingerprint = machine_fingerprint()
    return {
        "version": POLICY_VERSION,
        "product": PRODUCT,
        "edition": os.environ.get("CEVITA_RELEASE_EDITION", "tester"),
        "require_license": env_required,
        "enforcement": "hard_blocking" if env_required else "available_not_hard_blocking",
        "source": "environment" if env_required else "default",
        "policy_file": str(paths.license_policy_file),
        "machine_fingerprint_short": fingerprint["short"],
        "created_at": None,
        "updated_at": None,
        "activation_customer": "",
        "install_id": None,
        "notes": [
            "Machine-bound policy is persistent when written by the installer.",
            "Commercial releases should set require_license=true so copying Cevita to another computer cannot run without a matching signed license.",
        ],
    }


def read_license_policy(paths: CevitaPaths) -> dict[str, Any]:
    policy = default_license_policy(paths)
    if paths.license_policy_file.exists():
        loaded = _read_json_file(paths.license_policy_file, {})
        if loaded.get("product") == PRODUCT:
            policy.update(loaded)
            policy["policy_file"] = str(paths.license_policy_file)
    policy["env_require_license"] = os.environ.get("CEVITA_REQUIRE_LICENSE") == "1"
    policy["effective_require_license"] = bool(policy.get("require_license")) or bool(policy["env_require_license"])
    policy["effective_enforcement"] = "hard_blocking" if policy["effective_require_license"] else "available_not_hard_blocking"
    expected_hash = policy.get("policy_hash")
    policy["policy_hash_valid"] = True
    if expected_hash:
        policy["policy_hash_valid"] = hmac.compare_digest(str(expected_hash), _policy_hash(policy))
    return policy


def write_license_policy(
    paths: CevitaPaths,
    *,
    require_license: bool,
    edition: str = "tester",
    activation_customer: str = "",
    source: str = "installer",
    reason: str = "",
) -> dict[str, Any]:
    fingerprint = machine_fingerprint()
    existing = read_license_policy(paths) if paths.license_policy_file.exists() else {}
    install_id = existing.get("install_id")
    if not install_id:
        seed = f"{PRODUCT}|install-policy-v1|{fingerprint['fingerprint']}|{activation_customer}|{utc_now()}"
        install_id = f"CEVITA-INSTALL-{hashlib.sha256(seed.encode('utf-8')).hexdigest()[:20]}"
    payload: dict[str, Any] = {
        "version": POLICY_VERSION,
        "product": PRODUCT,
        "edition": edition,
        "require_license": bool(require_license),
        "enforcement": "hard_blocking" if require_license else "available_not_hard_blocking",
        "source": source,
        "reason": reason,
        "install_id": install_id,
        "activation_customer": activation_customer,
        "machine_fingerprint": fingerprint["fingerprint"],
        "machine_fingerprint_short": fingerprint["short"],
        "created_at": existing.get("created_at") or utc_now(),
        "updated_at": utc_now(),
        "policy_file": str(paths.license_policy_file),
        "notes": [
            "This policy is evaluated even when CEVITA_REQUIRE_LICENSE is not set.",
            "A copied runtime with require_license=true still needs a signed license for the current computer fingerprint.",
            "This is a practical machine-bound commercial guard, not a claim of impossible-to-crack DRM.",
        ],
    }
    payload["policy_hash"] = _policy_hash(payload)
    _write_json_file(paths.license_policy_file, payload)
    return {
        "ok": True,
        "written": True,
        "policy_file": str(paths.license_policy_file),
        "policy": read_license_policy(paths),
    }


def _parse_json_source(source: str) -> dict[str, Any]:
    if source.lstrip().startswith("{"):
        text = source
    else:
        source_path = Path(source).expanduser()
        try:
            text = source_path.read_text(encoding="utf-8-sig") if source_path.exists() else source
        except OSError:
            text = source
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("JSON source must be an object")
    return payload


def _fingerprint_from_activation_request(source: str) -> tuple[dict[str, Any], dict[str, Any]]:
    request = _parse_json_source(source)
    machine = request.get("machine_fingerprint")
    if not isinstance(machine, dict):
        raise ValueError("activation request is missing machine_fingerprint")
    fingerprint = str(machine.get("fingerprint", ""))
    if len(fingerprint) < 16:
        raise ValueError("activation request machine_fingerprint is invalid")
    normalized = {
        "algorithm": str(machine.get("algorithm", "sha256-machine-v1")),
        "fingerprint": fingerprint,
        "short": str(machine.get("short") or fingerprint[:16]),
        "components_present": list(machine.get("components_present", [])) if isinstance(machine.get("components_present"), list) else [],
    }
    return request, normalized


def _empty_issuer_ledger() -> dict[str, Any]:
    return {"version": LICENSE_VERSION, "product": PRODUCT, "records": []}


def _load_issuer_ledger(paths: CevitaPaths) -> dict[str, Any]:
    ledger = _read_json_file(paths.issuer_ledger_file, _empty_issuer_ledger())
    ledger.setdefault("version", LICENSE_VERSION)
    ledger.setdefault("product", PRODUCT)
    ledger.setdefault("records", [])
    if not isinstance(ledger["records"], list):
        ledger["records"] = []
    return ledger


def _write_issuer_ledger(paths: CevitaPaths, ledger: dict[str, Any]) -> None:
    _write_json_file(paths.issuer_ledger_file, ledger)


def _empty_commercial_ledger() -> dict[str, Any]:
    return {"version": COMMERCIAL_LEDGER_VERSION, "product": PRODUCT, "customers": [], "orders": [], "payments": [], "activations": []}


def _load_commercial_ledger(paths: CevitaPaths) -> dict[str, Any]:
    ledger = _read_json_file(paths.commercial_ledger_file, _empty_commercial_ledger())
    ledger.setdefault("version", COMMERCIAL_LEDGER_VERSION)
    ledger.setdefault("product", PRODUCT)
    ledger.setdefault("customers", [])
    ledger.setdefault("orders", [])
    ledger.setdefault("payments", [])
    ledger.setdefault("activations", [])
    if not isinstance(ledger["customers"], list):
        ledger["customers"] = []
    if not isinstance(ledger["orders"], list):
        ledger["orders"] = []
    if not isinstance(ledger["payments"], list):
        ledger["payments"] = []
    if not isinstance(ledger["activations"], list):
        ledger["activations"] = []
    return ledger


def _write_commercial_ledger(paths: CevitaPaths, ledger: dict[str, Any]) -> None:
    ledger["updated_at"] = utc_now()
    _write_json_file(paths.commercial_ledger_file, ledger)


def _generated_order_id(customer: str, plan: str) -> str:
    seed = f"{PRODUCT}|commercial-order-v1|{customer}|{plan}|{utc_now()}"
    return f"CEVITA-ORDER-{hashlib.sha256(seed.encode('utf-8')).hexdigest()[:16].upper()}"


def _generated_customer_id(name: str, email: str) -> str:
    seed = f"{PRODUCT}|commercial-customer-v1|{name}|{email}|{utc_now()}"
    return f"CEVITA-CUST-{hashlib.sha256(seed.encode('utf-8')).hexdigest()[:14].upper()}"


def _generated_payment_id(order_id: str, provider: str, payment_ref: str) -> str:
    seed = f"{PRODUCT}|commercial-payment-v1|{order_id}|{provider}|{payment_ref}|{utc_now()}"
    return f"CEVITA-PAY-{hashlib.sha256(seed.encode('utf-8')).hexdigest()[:16].upper()}"


def _generated_license_id(order_id: str, machine_short: str) -> str:
    clean_order = "".join(ch for ch in order_id.upper() if ch.isalnum() or ch in "-_")[:40]
    return f"CEVITA-LIC-{clean_order}-{machine_short.upper()}"


def _generate_activation_key() -> str:
    raw = secrets.token_hex(12).upper()
    return "CEVITA-ACT-" + "-".join(raw[index : index + 4] for index in range(0, len(raw), 4))


def _activation_key_hash(order_id: str, activation_key: str) -> str:
    normalized = activation_key.strip().upper()
    return hashlib.sha256(f"{PRODUCT}|order-activation-key-v1|{order_id}|{normalized}".encode("utf-8")).hexdigest()


def _activation_key_last4(activation_key: str) -> str:
    clean = "".join(ch for ch in activation_key.strip().upper() if ch.isalnum())
    return clean[-4:] if len(clean) >= 4 else clean


def _order_activation_key_valid(order: dict[str, Any], activation_key: str) -> bool:
    expected = str(order.get("activation_key_hash", ""))
    if not expected or not activation_key.strip():
        return False
    actual = _activation_key_hash(str(order.get("order_id", "")), activation_key)
    return hmac.compare_digest(expected, actual)


def _public_order(order: dict[str, Any]) -> dict[str, Any]:
    hidden = {"activation_key_hash"}
    clean = {key: value for key, value in order.items() if key not in hidden}
    if order.get("activation_key_hash"):
        clean["activation_key_configured"] = True
    return clean


def _find_order(ledger: dict[str, Any], order_id: str) -> dict[str, Any] | None:
    return next(
        (
            item
            for item in ledger.get("orders", [])
            if isinstance(item, dict) and str(item.get("order_id", "")).lower() == order_id.lower()
        ),
        None,
    )


def _find_customer(ledger: dict[str, Any], *, customer_id: str = "", email: str = "") -> dict[str, Any] | None:
    customer_id = customer_id.strip().lower()
    email = email.strip().lower()
    for item in ledger.get("customers", []):
        if not isinstance(item, dict):
            continue
        if customer_id and str(item.get("customer_id", "")).lower() == customer_id:
            return item
        if email and str(item.get("email", "")).lower() == email:
            return item
    return None


def _payment_summary(ledger: dict[str, Any], order_id: str) -> dict[str, Any]:
    payments = [
        item
        for item in ledger.get("payments", [])
        if isinstance(item, dict) and item.get("order_id") == order_id
    ]
    paid = sum(float(item.get("amount", 0) or 0) for item in payments if item.get("status") == "paid")
    pending = sum(float(item.get("amount", 0) or 0) for item in payments if item.get("status") == "pending")
    refunded = sum(float(item.get("amount", 0) or 0) for item in payments if item.get("status") == "refunded")
    failed_count = len([item for item in payments if item.get("status") == "failed"])
    currencies = sorted({str(item.get("currency", "")) for item in payments if item.get("currency")})
    return {
        "paid_amount": round(paid, 2),
        "pending_amount": round(pending, 2),
        "refunded_amount": round(refunded, 2),
        "failed_count": failed_count,
        "payment_count": len(payments),
        "currencies": currencies,
        "payments": payments[-20:],
    }


def _refresh_order_payment_state(ledger: dict[str, Any], order: dict[str, Any]) -> dict[str, Any]:
    summary = _payment_summary(ledger, str(order.get("order_id", "")))
    amount_due = float(order.get("amount_due", 0) or 0)
    paid = float(summary.get("paid_amount", 0) or 0)
    pending = float(summary.get("pending_amount", 0) or 0)
    if amount_due <= 0:
        payment_status = "paid" if paid > 0 else "not_required"
    elif paid >= amount_due:
        payment_status = "paid"
    elif paid > 0:
        payment_status = "partial"
    elif pending > 0:
        payment_status = "pending"
    else:
        payment_status = "unpaid"
    order["paid_amount"] = round(paid, 2)
    order["pending_amount"] = round(pending, 2)
    order["payment_status"] = payment_status
    return summary


def _order_expired(order: dict[str, Any]) -> bool:
    expires_at = order.get("expires_at")
    if not expires_at:
        return False
    try:
        expiry = datetime.fromisoformat(str(expires_at).replace("Z", "+00:00"))
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) > expiry
    except ValueError:
        return True


def _commercial_active_activations(ledger: dict[str, Any], order_id: str, revoked: set[str]) -> list[dict[str, Any]]:
    return [
        item
        for item in ledger.get("activations", [])
        if isinstance(item, dict)
        and item.get("order_id") == order_id
        and item.get("status") == "active"
        and item.get("license_id") not in revoked
    ]


def _empty_revocations() -> dict[str, Any]:
    return {"version": LICENSE_VERSION, "product": PRODUCT, "revoked": []}


def _load_revocations(paths: CevitaPaths) -> dict[str, Any]:
    revocations = _read_json_file(paths.license_revocations_file, _empty_revocations())
    revocations.setdefault("version", LICENSE_VERSION)
    revocations.setdefault("product", PRODUCT)
    revocations.setdefault("revoked", [])
    if not isinstance(revocations["revoked"], list):
        revocations["revoked"] = []
    return revocations


def _write_revocations(paths: CevitaPaths, revocations: dict[str, Any]) -> None:
    _write_json_file(paths.license_revocations_file, revocations)


def _revoked_license_ids(paths: CevitaPaths) -> set[str]:
    revocations = _load_revocations(paths)
    return {
        str(item.get("license_id"))
        for item in revocations.get("revoked", [])
        if isinstance(item, dict) and item.get("license_id")
    }


def _check_issuer_seat_limit(
    paths: CevitaPaths,
    *,
    customer: str,
    plan: str,
    machine_short: str,
    max_machines: int,
    seat_scope: str | None = None,
) -> dict[str, Any]:
    if max_machines <= 0:
        return {"ok": False, "reason": "invalid_max_machines", "max_machines": max_machines}
    ledger = _load_issuer_ledger(paths)
    revoked = _revoked_license_ids(paths)
    active_records = [
        item
        for item in ledger.get("records", [])
        if isinstance(item, dict)
        and item.get("status") == "active"
        and item.get("customer") == customer
        and item.get("plan") == plan
        and (seat_scope is None or item.get("seat_scope") == seat_scope)
        and item.get("license_id") not in revoked
    ]
    active_machines = sorted({str(item.get("machine_fingerprint_short", "")) for item in active_records if item.get("machine_fingerprint_short")})
    if machine_short in active_machines:
        return {"ok": True, "active_machines": active_machines, "seat_count": len(active_machines)}
    if len(active_machines) >= max_machines:
        return {
            "ok": False,
            "reason": "seat_limit_exceeded",
            "customer": customer,
            "plan": plan,
            "max_machines": max_machines,
            "active_machines": active_machines,
        }
    return {"ok": True, "active_machines": active_machines, "seat_count": len(active_machines)}


def _record_issued_license(
    paths: CevitaPaths,
    *,
    license_payload: dict[str, Any],
    activation_request_payload: dict[str, Any] | None,
    output_file: str | None,
) -> dict[str, Any]:
    ledger = _load_issuer_ledger(paths)
    records = [item for item in ledger.get("records", []) if isinstance(item, dict)]
    license_id = str(license_payload.get("license_id", ""))
    records = [item for item in records if item.get("license_id") != license_id]
    records.append(
        {
            "license_id": license_id,
            "customer": license_payload.get("customer"),
            "plan": license_payload.get("plan"),
            "seat_scope": license_payload.get("seat_scope"),
            "features": license_payload.get("features", []),
            "machine_fingerprint_short": license_payload.get("machine_fingerprint_short"),
            "machine_fingerprint": license_payload.get("machine_fingerprint"),
            "max_machines": license_payload.get("max_machines"),
            "activation_request_id": license_payload.get("activation_request_id"),
            "activation_customer": activation_request_payload.get("customer") if activation_request_payload else None,
            "issued_at": license_payload.get("issued_at"),
            "expires_at": license_payload.get("expires_at"),
            "key_id": license_payload.get("key_id"),
            "signature_algorithm": license_payload.get("signature_algorithm"),
            "status": "active",
            "license_file": output_file,
        }
    )
    ledger["records"] = records
    ledger["updated_at"] = utc_now()
    _write_issuer_ledger(paths, ledger)
    return {"ledger_file": str(paths.issuer_ledger_file), "active_record_count": len(records)}


def _windows_machine_guid() -> str:
    if platform.system().lower() != "windows":
        return ""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
            value, _ = winreg.QueryValueEx(key, "MachineGuid")
            return str(value)
    except Exception:
        return ""


def machine_components() -> dict[str, str]:
    override = os.environ.get("CEVITA_TEST_MACHINE_ID")
    if override and os.environ.get("CEVITA_INTERNAL_TEST_MODE") == "1":
        return {"override": override}
    return {
        "machine_guid": _windows_machine_guid(),
        "node": platform.node(),
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "mac": f"{uuid.getnode():012x}",
    }


def machine_fingerprint() -> dict[str, Any]:
    components = machine_components()
    normalized = json.dumps(components, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(f"{PRODUCT}|machine-v1|{normalized}".encode("utf-8")).hexdigest()
    return {
        "algorithm": "sha256-machine-v1",
        "fingerprint": digest,
        "short": digest[:16],
        "components_present": sorted(key for key, value in components.items() if value),
    }


def activation_request(
    paths: CevitaPaths,
    *,
    customer: str = "",
    plan: str = "tester",
    write: bool = True,
) -> dict[str, Any]:
    fingerprint = machine_fingerprint()
    requested_at = utc_now()
    request_seed = f"{PRODUCT}|activation-request-v1|{fingerprint['fingerprint']}|{customer}|{plan}|{requested_at}"
    request_id = hashlib.sha256(request_seed.encode("utf-8")).hexdigest()[:24]
    payload: dict[str, Any] = {
        "version": LICENSE_VERSION,
        "product": PRODUCT,
        "request_id": f"CEVITA-REQ-{request_id}",
        "customer": customer,
        "requested_plan": plan,
        "requested_at": requested_at,
        "machine_fingerprint": fingerprint,
        "host": {
            "node": platform.node(),
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
        },
        "instructions": [
            "Send this activation request to the Cevita license issuer.",
            "A valid license is bound to this machine fingerprint and cannot be copied to another computer.",
        ],
    }
    if write:
        paths.activation_request_file.parent.mkdir(parents=True, exist_ok=True)
        paths.activation_request_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8-sig", newline="\n")
    return {
        "ok": True,
        "request": payload,
        "request_file": str(paths.activation_request_file) if write else None,
    }


def issue_license(
    paths: CevitaPaths,
    *,
    customer: str,
    license_id: str,
    plan: str = "tester",
    expires_at: str | None = None,
    features: list[str] | None = None,
    max_machines: int = 1,
    seat_scope: str | None = None,
    private_key_file: str | None = None,
    activation_request_source: str | None = None,
    output_file: str | None = None,
    allow_dev_insecure: bool = False,
    write: bool = True,
) -> dict[str, Any]:
    activation_payload: dict[str, Any] | None = None
    try:
        if activation_request_source:
            activation_payload, fingerprint = _fingerprint_from_activation_request(activation_request_source)
        else:
            fingerprint = machine_fingerprint()
    except Exception as exc:
        return {
            "ok": False,
            "issued": False,
            "reason": "invalid_activation_request",
            "detail": str(exc),
        }
    selected_private_key_file = None if allow_dev_insecure else (private_key_file or os.environ.get("CEVITA_LICENSE_PRIVATE_KEY_FILE"))
    private_key: dict[str, Any] | None = None
    if selected_private_key_file:
        private_key = _load_private_key(selected_private_key_file)
        signature_algorithm = RS256_ALGORITHM
        issuer = "Cevita offline private-key issuer"
        key_id = str(private_key.get("key_id", ""))
    elif allow_dev_insecure or (
        os.environ.get("CEVITA_INTERNAL_TEST_MODE") == "1"
        and os.environ.get("CEVITA_ALLOW_DEV_LICENSE_ISSUE") == "1"
    ):
        signature_algorithm = DEV_HMAC_ALGORITHM
        issuer = "Cevita local dev issuer"
        key_id = "dev-hmac"
    else:
        return {
            "ok": False,
            "issued": False,
            "reason": "missing_private_key",
            "required": "Pass --private-key or set CEVITA_LICENSE_PRIVATE_KEY_FILE. Use --dev-insecure only for local tests.",
        }
    if private_key is not None:
        seat_check = _check_issuer_seat_limit(
            paths,
            customer=customer,
            plan=plan,
            machine_short=str(fingerprint["short"]),
            max_machines=max_machines,
            seat_scope=seat_scope,
        )
        if not seat_check.get("ok"):
            return {
                "ok": False,
                "issued": False,
                "reason": seat_check.get("reason", "seat_check_failed"),
                "seat_check": seat_check,
                "ledger_file": str(paths.issuer_ledger_file),
            }
    payload: dict[str, Any] = {
        "version": LICENSE_VERSION,
        "product": PRODUCT,
        "license_id": license_id,
        "customer": customer,
        "plan": plan,
        "seat_scope": seat_scope,
        "features": features or ["core", "memory", "quality-gate", "learning-vault"],
        "machine_fingerprint": fingerprint["fingerprint"],
        "machine_fingerprint_short": fingerprint["short"],
        "max_machines": max_machines,
        "activation_request_id": activation_payload.get("request_id") if activation_payload else None,
        "issued_at": utc_now(),
        "expires_at": expires_at,
        "issuer": issuer,
        "key_id": key_id,
        "signature_algorithm": signature_algorithm,
    }
    if private_key is not None:
        payload["signature"] = _sign_rs256(payload, private_key)
    else:
        payload["signature"] = _sign_hmac_dev(payload)
    target_file: str | None = None
    if output_file:
        target = Path(output_file).expanduser()
        _write_json_file(target, payload)
        target_file = str(target)
    elif write:
        _write_json_file(paths.license_file, payload)
        target_file = str(paths.license_file)
    ledger_info: dict[str, Any] | None = None
    if private_key is not None:
        ledger_info = _record_issued_license(
            paths,
            license_payload=payload,
            activation_request_payload=activation_payload,
            output_file=target_file,
        )
    return {
        "ok": True,
        "issued": True,
        "license": payload,
        "license_file": target_file,
        "issuer_ledger": ledger_info,
        "warning": (
            "This license is signed by an offline private key; keep the private key outside tester packages."
            if private_key is not None
            else "This is an insecure local dev license. Do not use it for commercial or external tester release."
        ),
    }


def commercial_customer_upsert(
    paths: CevitaPaths,
    *,
    customer_id: str = "",
    name: str = "",
    email: str = "",
    company: str = "",
    phone: str = "",
    status: str = "active",
    notes: str = "",
) -> dict[str, Any]:
    name = name.strip()
    email = email.strip()
    if not name and not email and not customer_id:
        return {"ok": False, "upserted": False, "reason": "customer_identity_required"}
    if status not in {"active", "suspended", "blocked"}:
        return {"ok": False, "upserted": False, "reason": "invalid_status", "status": status}
    ledger = _load_commercial_ledger(paths)
    customer = _find_customer(ledger, customer_id=customer_id, email=email)
    created = customer is None
    if customer is None:
        customer = {
            "customer_id": customer_id.strip() or _generated_customer_id(name or company or email, email),
            "created_at": utc_now(),
        }
        ledger["customers"].append(customer)
    customer.update(
        {
            "name": name or customer.get("name", ""),
            "email": email or customer.get("email", ""),
            "company": company.strip() or customer.get("company", ""),
            "phone": phone.strip() or customer.get("phone", ""),
            "status": status,
            "notes": notes,
            "updated_at": utc_now(),
        }
    )
    _write_commercial_ledger(paths, ledger)
    return {"ok": True, "upserted": True, "created": created, "customer": customer, "commercial_ledger_file": str(paths.commercial_ledger_file)}


def commercial_customer_status(paths: CevitaPaths, *, customer_id: str = "", email: str = "") -> dict[str, Any]:
    ledger = _load_commercial_ledger(paths)
    customers = [item for item in ledger.get("customers", []) if isinstance(item, dict)]
    if customer_id:
        customers = [item for item in customers if str(item.get("customer_id", "")).lower() == customer_id.lower()]
    if email:
        customers = [item for item in customers if str(item.get("email", "")).lower() == email.lower()]
    orders = [item for item in ledger.get("orders", []) if isinstance(item, dict)]
    for customer in customers:
        customer_orders = [
            item
            for item in orders
            if item.get("customer_id") == customer.get("customer_id")
            or (customer.get("email") and item.get("email") == customer.get("email"))
            or item.get("customer") == customer.get("name")
        ]
        customer["order_count"] = len(customer_orders)
        customer["active_order_count"] = len([item for item in customer_orders if item.get("status") == "active"])
    return {
        "ok": True,
        "commercial_ledger_file": str(paths.commercial_ledger_file),
        "customer_count": len(customers),
        "customers": customers,
    }


def commercial_order_create(
    paths: CevitaPaths,
    *,
    customer: str,
    order_id: str = "",
    customer_id: str = "",
    plan: str = "commercial",
    seats: int = 1,
    email: str = "",
    amount_due: float = 0.0,
    currency: str = "USD",
    expires_at: str | None = None,
    features: list[str] | None = None,
    payment_ref: str = "",
    notes: str = "",
    status: str = "active",
    activation_key: str = "",
) -> dict[str, Any]:
    customer = customer.strip()
    if not customer:
        return {"ok": False, "created": False, "reason": "customer_required"}
    if seats <= 0:
        return {"ok": False, "created": False, "reason": "invalid_seats", "seats": seats}
    if status not in {"active", "suspended", "cancelled"}:
        return {"ok": False, "created": False, "reason": "invalid_status", "status": status}
    order_id = order_id.strip() or _generated_order_id(customer, plan)
    ledger = _load_commercial_ledger(paths)
    if _find_order(ledger, order_id):
        return {"ok": False, "created": False, "reason": "order_exists", "order_id": order_id}
    final_activation_key = activation_key.strip() or _generate_activation_key()
    linked_customer = _find_customer(ledger, customer_id=customer_id, email=email)
    if linked_customer is None and (customer_id or email):
        linked_customer = {
            "customer_id": customer_id.strip() or _generated_customer_id(customer, email),
            "name": customer,
            "email": email.strip(),
            "company": "",
            "phone": "",
            "status": "active",
            "notes": "created from order",
            "created_at": utc_now(),
            "updated_at": utc_now(),
        }
        ledger["customers"].append(linked_customer)
    order = {
        "order_id": order_id,
        "customer_id": linked_customer.get("customer_id") if linked_customer else customer_id,
        "customer": customer,
        "email": email.strip(),
        "plan": plan,
        "seats": seats,
        "status": status,
        "amount_due": round(float(amount_due or 0), 2),
        "currency": currency,
        "payment_status": "unpaid" if float(amount_due or 0) > 0 else "not_required",
        "paid_amount": 0,
        "pending_amount": 0,
        "features": features or ["core", "memory", "quality-gate", "learning-vault", "life-kernel", "mcp"],
        "payment_ref": payment_ref,
        "activation_key_hash": _activation_key_hash(order_id, final_activation_key),
        "activation_key_last4": _activation_key_last4(final_activation_key),
        "notes": notes,
        "created_at": utc_now(),
        "updated_at": utc_now(),
        "expires_at": expires_at,
    }
    ledger["orders"].append(order)
    _write_commercial_ledger(paths, ledger)
    return {
        "ok": True,
        "created": True,
        "order": {**_public_order(order), "activation_key": final_activation_key},
        "activation_key": final_activation_key,
        "commercial_ledger_file": str(paths.commercial_ledger_file),
    }


def commercial_payment_record(
    paths: CevitaPaths,
    *,
    order_id: str,
    amount: float,
    currency: str = "USD",
    provider: str = "manual",
    payment_ref: str = "",
    status: str = "paid",
    notes: str = "",
    received_at: str | None = None,
) -> dict[str, Any]:
    if amount < 0:
        return {"ok": False, "recorded": False, "reason": "invalid_amount", "amount": amount}
    if status not in {"paid", "pending", "failed", "refunded"}:
        return {"ok": False, "recorded": False, "reason": "invalid_status", "status": status}
    ledger = _load_commercial_ledger(paths)
    order = _find_order(ledger, order_id)
    if not order:
        return {"ok": False, "recorded": False, "reason": "order_not_found", "order_id": order_id}
    payments = [item for item in ledger.get("payments", []) if isinstance(item, dict)]
    existing = None
    if payment_ref:
        existing = next(
            (
                item
                for item in payments
                if item.get("order_id") == order_id and item.get("provider") == provider and item.get("payment_ref") == payment_ref
            ),
            None,
        )
    created = existing is None
    payment = existing or {
        "payment_id": _generated_payment_id(order_id, provider, payment_ref),
        "order_id": order_id,
        "created_at": utc_now(),
    }
    payment.update(
        {
            "amount": round(float(amount), 2),
            "currency": currency,
            "provider": provider,
            "payment_ref": payment_ref,
            "status": status,
            "notes": notes,
            "received_at": received_at or utc_now(),
            "updated_at": utc_now(),
        }
    )
    if created:
        payments.append(payment)
    ledger["payments"] = payments
    summary = _refresh_order_payment_state(ledger, order)
    order["updated_at"] = utc_now()
    _write_commercial_ledger(paths, ledger)
    return {
        "ok": True,
        "recorded": True,
        "created": created,
        "payment": payment,
        "order": _public_order(order),
        "payment_summary": summary,
        "commercial_ledger_file": str(paths.commercial_ledger_file),
    }


def commercial_order_status(paths: CevitaPaths, *, order_id: str | None = None, customer: str | None = None) -> dict[str, Any]:
    ledger = _load_commercial_ledger(paths)
    revoked = _revoked_license_ids(paths)
    orders = [item for item in ledger.get("orders", []) if isinstance(item, dict)]
    if order_id:
        orders = [item for item in orders if str(item.get("order_id", "")).lower() == order_id.lower()]
    if customer:
        orders = [item for item in orders if str(item.get("customer", "")).lower() == customer.lower()]
    activations = [item for item in ledger.get("activations", []) if isinstance(item, dict)]
    enriched: list[dict[str, Any]] = []
    for order in orders:
        payment_summary = _refresh_order_payment_state(ledger, order)
        active = _commercial_active_activations(ledger, str(order.get("order_id")), revoked)
        machines = sorted({str(item.get("machine_fingerprint_short", "")) for item in active if item.get("machine_fingerprint_short")})
        enriched.append(
            {
                **_public_order(order),
                "expired": _order_expired(order),
                "payment_summary": payment_summary,
                "active_machine_count": len(machines),
                "active_machines": machines,
                "remaining_seats": max(0, int(order.get("seats", 0)) - len(machines)),
            }
        )
    return {
        "ok": True,
        "commercial_ledger_file": str(paths.commercial_ledger_file),
        "order_count": len(enriched),
        "activation_count": len(activations),
        "orders": enriched,
    }


def commercial_order_renew(
    paths: CevitaPaths,
    *,
    order_id: str,
    seats: int | None = None,
    expires_at: str | None = None,
    status: str = "active",
    notes: str = "",
) -> dict[str, Any]:
    ledger = _load_commercial_ledger(paths)
    order = _find_order(ledger, order_id)
    if not order:
        return {"ok": False, "renewed": False, "reason": "order_not_found", "order_id": order_id}
    if seats is not None:
        if seats <= 0:
            return {"ok": False, "renewed": False, "reason": "invalid_seats", "seats": seats}
        order["seats"] = seats
    if status not in {"active", "suspended", "cancelled"}:
        return {"ok": False, "renewed": False, "reason": "invalid_status", "status": status}
    order["status"] = status
    if expires_at is not None:
        order["expires_at"] = expires_at
    if notes:
        order["notes"] = notes
    order["updated_at"] = utc_now()
    _write_commercial_ledger(paths, ledger)
    return {"ok": True, "renewed": True, "order": _public_order(order), "commercial_ledger_file": str(paths.commercial_ledger_file)}


def commercial_activate_license(
    paths: CevitaPaths,
    *,
    order_id: str,
    activation_request_source: str,
    private_key_file: str | None = None,
    license_id: str = "",
    output_file: str | None = None,
    expires_at: str | None = None,
    features: list[str] | None = None,
) -> dict[str, Any]:
    ledger = _load_commercial_ledger(paths)
    order = _find_order(ledger, order_id)
    if not order:
        return {"ok": False, "issued": False, "reason": "order_not_found", "order_id": order_id}
    if order.get("status") != "active":
        return {"ok": False, "issued": False, "reason": "order_not_active", "order_id": order_id, "status": order.get("status")}
    if _order_expired(order):
        return {"ok": False, "issued": False, "reason": "order_expired", "order_id": order_id, "expires_at": order.get("expires_at")}
    payment_summary = _refresh_order_payment_state(ledger, order)
    if float(order.get("amount_due", 0) or 0) > 0 and order.get("payment_status") != "paid":
        return {
            "ok": False,
            "issued": False,
            "reason": "payment_required",
            "order_id": order_id,
            "payment_status": order.get("payment_status"),
            "amount_due": order.get("amount_due"),
            "paid_amount": order.get("paid_amount"),
            "payment_summary": payment_summary,
        }
    try:
        activation_payload, fingerprint = _fingerprint_from_activation_request(activation_request_source)
    except Exception as exc:
        return {"ok": False, "issued": False, "reason": "invalid_activation_request", "detail": str(exc)}

    seats = int(order.get("seats", 1))
    revoked = _revoked_license_ids(paths)
    active = _commercial_active_activations(ledger, order_id, revoked)
    active_machines = sorted({str(item.get("machine_fingerprint_short", "")) for item in active if item.get("machine_fingerprint_short")})
    machine_short = str(fingerprint["short"])
    if machine_short not in active_machines and len(active_machines) >= seats:
        return {
            "ok": False,
            "issued": False,
            "reason": "seat_limit_exceeded",
            "order_id": order_id,
            "seats": seats,
            "active_machines": active_machines,
        }

    final_license_id = license_id.strip() or _generated_license_id(order_id, machine_short)
    final_expires_at = expires_at if expires_at is not None else order.get("expires_at")
    final_features = features or list(order.get("features", ["core", "memory", "quality-gate", "learning-vault"]))
    result = issue_license(
        paths,
        customer=str(order.get("customer", "")),
        license_id=final_license_id,
        plan=str(order.get("plan", "commercial")),
        expires_at=final_expires_at,
        features=[str(item) for item in final_features],
        max_machines=seats,
        seat_scope=order_id,
        private_key_file=private_key_file,
        activation_request_source=json.dumps(activation_payload, ensure_ascii=False),
        output_file=output_file,
        write=False,
    )
    if not result.get("ok"):
        return {**result, "order_id": order_id, "commercial_ledger_file": str(paths.commercial_ledger_file)}

    activations = [item for item in ledger.get("activations", []) if isinstance(item, dict)]
    activations = [item for item in activations if item.get("license_id") != final_license_id]
    activations.append(
        {
            "order_id": order_id,
            "license_id": final_license_id,
            "customer": order.get("customer"),
            "plan": order.get("plan"),
            "machine_fingerprint": fingerprint["fingerprint"],
            "machine_fingerprint_short": machine_short,
            "activation_request_id": activation_payload.get("request_id"),
            "status": "active",
            "issued_at": result.get("license", {}).get("issued_at"),
            "expires_at": final_expires_at,
            "license_file": result.get("license_file"),
        }
    )
    ledger["activations"] = activations
    _write_commercial_ledger(paths, ledger)
    active_after = _commercial_active_activations(ledger, order_id, revoked)
    result["commercial_order"] = {
        "order_id": order_id,
        "seats": seats,
        "active_machine_count": len({str(item.get("machine_fingerprint_short", "")) for item in active_after}),
        "remaining_seats": max(0, seats - len({str(item.get("machine_fingerprint_short", "")) for item in active_after})),
        "commercial_ledger_file": str(paths.commercial_ledger_file),
    }
    return result


def commercial_activate_customer_license(
    paths: CevitaPaths,
    *,
    order_id: str,
    activation_key: str,
    activation_request_source: str,
    private_key_file: str | None = None,
    license_id: str = "",
    output_file: str | None = None,
    expires_at: str | None = None,
    features: list[str] | None = None,
) -> dict[str, Any]:
    ledger = _load_commercial_ledger(paths)
    order = _find_order(ledger, order_id)
    if not order:
        return {"ok": False, "issued": False, "reason": "order_not_found", "order_id": order_id}
    if not order.get("activation_key_hash"):
        return {"ok": False, "issued": False, "reason": "activation_key_not_configured", "order_id": order_id}
    if not _order_activation_key_valid(order, activation_key):
        return {
            "ok": False,
            "issued": False,
            "reason": "invalid_activation_key",
            "order_id": order_id,
            "activation_key_last4": _activation_key_last4(activation_key),
        }
    result = commercial_activate_license(
        paths,
        order_id=order_id,
        activation_request_source=activation_request_source,
        private_key_file=private_key_file,
        license_id=license_id,
        output_file=output_file,
        expires_at=expires_at,
        features=features,
    )
    result["activation_key_last4"] = order.get("activation_key_last4")
    result["customer_activation"] = True
    return result


def _post_json(url: str, payload: dict[str, Any], *, timeout: float = 20.0) -> dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": f"Cevita-activation-client/{__version__}"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            text = response.read(2 * 1024 * 1024).decode("utf-8")
            result = json.loads(text) if text.strip() else {}
            if isinstance(result, dict):
                result["_http_status"] = response.status
                return result
            return {"ok": False, "reason": "bad_json_response", "_http_status": response.status}
    except HTTPError as exc:
        text = exc.read(2 * 1024 * 1024).decode("utf-8", errors="replace")
        try:
            result = json.loads(text) if text.strip() else {}
        except json.JSONDecodeError:
            result = {"ok": False, "reason": "http_error", "detail": text[:500]}
        if isinstance(result, dict):
            result["_http_status"] = exc.code
            return result
        return {"ok": False, "reason": "http_error", "detail": str(exc), "_http_status": exc.code}
    except (OSError, URLError) as exc:
        return {"ok": False, "reason": "request_failed", "detail": str(exc), "url": url}


def commercial_activate_online(
    paths: CevitaPaths,
    *,
    server_url: str,
    order_id: str,
    activation_key: str,
    customer: str = "",
    plan: str = "commercial",
    timeout: float = 20.0,
) -> dict[str, Any]:
    if not server_url.lower().startswith(("http://", "https://")):
        return {"ok": False, "activated": False, "reason": "server_url_must_be_http_or_https", "server_url": server_url}
    parsed_server = urlparse(server_url)
    if parsed_server.scheme != "https" and not (
        parsed_server.scheme == "http" and parsed_server.hostname in {"127.0.0.1", "localhost", "::1"}
    ):
        return {
            "ok": False,
            "activated": False,
            "reason": "https_required_for_remote_activation",
            "server_url": server_url,
        }
    request_payload = activation_request(paths, customer=customer or order_id, plan=plan, write=True)["request"]
    endpoint = urljoin(server_url.rstrip("/") + "/", "commercial/activation/activate")
    response = _post_json(
        endpoint,
        {
            "order_id": order_id,
            "activation_key": activation_key,
            "activation_request": request_payload,
        },
        timeout=timeout,
    )
    if not response.get("ok") or not isinstance(response.get("license"), dict):
        return {
            "ok": False,
            "activated": False,
            "reason": response.get("reason") or response.get("error") or "activation_server_rejected",
            "server_response": response,
            "request_file": str(paths.activation_request_file),
        }
    install_result = install_license(paths, json.dumps(response["license"], ensure_ascii=False))
    return {
        "ok": bool(install_result.get("ok")),
        "activated": bool(install_result.get("ok")),
        "reason": install_result.get("status", {}).get("reason", response.get("reason", "active")),
        "server_url": server_url,
        "endpoint": endpoint,
        "order_id": order_id,
        "activation_key_last4": _activation_key_last4(activation_key),
        "request_file": str(paths.activation_request_file),
        "license_file": install_result.get("license_file"),
        "install_result": install_result,
        "server_response": {
            key: value
            for key, value in response.items()
            if key not in {"license"}
        },
    }


def install_license(paths: CevitaPaths, source: str) -> dict[str, Any]:
    source_path = Path(source).expanduser()
    text = source_path.read_text(encoding="utf-8-sig") if source_path.exists() else source
    payload = json.loads(text)
    status = validate_license_payload(payload, paths=paths)
    if not status["valid"]:
        return {"ok": False, "installed": False, "status": status}
    paths.license_file.parent.mkdir(parents=True, exist_ok=True)
    paths.license_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8-sig", newline="\n")
    return {"ok": True, "installed": True, "license_file": str(paths.license_file), "status": status}


def validate_license_payload(payload: dict[str, Any], *, paths: CevitaPaths | None = None) -> dict[str, Any]:
    if payload.get("product") != PRODUCT:
        return {"valid": False, "reason": "wrong_product", "license": payload}
    signature_algorithm = str(payload.get("signature_algorithm", ""))
    key_id = str(payload.get("key_id", ""))
    if signature_algorithm == RS256_ALGORITHM:
        public_key = TRUSTED_PUBLIC_KEYS.get(key_id)
        if not public_key:
            return {"valid": False, "reason": "unknown_public_key", "license_id": payload.get("license_id"), "key_id": key_id}
        if not _verify_rs256(payload, public_key):
            return {"valid": False, "reason": "bad_signature", "license_id": payload.get("license_id"), "key_id": key_id}
    elif signature_algorithm == DEV_HMAC_ALGORITHM:
        if not (
            os.environ.get("CEVITA_INTERNAL_TEST_MODE") == "1"
            and os.environ.get("CEVITA_ACCEPT_DEV_LICENSES") == "1"
        ):
            return {"valid": False, "reason": "dev_license_not_accepted", "license_id": payload.get("license_id")}
        expected = _sign_hmac_dev(payload)
        actual = str(payload.get("signature", ""))
        if not actual or not _constant_time_equal(expected, actual):
            return {"valid": False, "reason": "bad_signature", "license_id": payload.get("license_id")}
    else:
        return {"valid": False, "reason": "unsupported_signature_algorithm", "license_id": payload.get("license_id"), "signature_algorithm": signature_algorithm}
    current = machine_fingerprint()
    if payload.get("machine_fingerprint") != current["fingerprint"]:
        return {
            "valid": False,
            "reason": "machine_mismatch",
            "license_id": payload.get("license_id"),
            "licensed_machine": payload.get("machine_fingerprint_short"),
            "current_machine": current["short"],
        }
    if paths is not None and str(payload.get("license_id", "")) in _revoked_license_ids(paths):
        return {
            "valid": False,
            "reason": "revoked",
            "license_id": payload.get("license_id"),
            "machine_fingerprint_short": payload.get("machine_fingerprint_short"),
            "revocation_file": str(paths.license_revocations_file),
        }
    expires_at = payload.get("expires_at")
    if expires_at:
        try:
            expiry = datetime.fromisoformat(str(expires_at).replace("Z", "+00:00"))
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) > expiry:
                return {"valid": False, "reason": "expired", "license_id": payload.get("license_id"), "expires_at": expires_at}
        except ValueError:
            return {"valid": False, "reason": "bad_expiry", "license_id": payload.get("license_id"), "expires_at": expires_at}
    return {
        "valid": True,
        "reason": "active",
        "license_id": payload.get("license_id"),
        "customer": payload.get("customer"),
        "plan": payload.get("plan"),
        "features": payload.get("features", []),
        "machine_fingerprint_short": current["short"],
        "expires_at": expires_at,
        "key_id": key_id,
        "signature_algorithm": signature_algorithm,
    }


def license_status(paths: CevitaPaths) -> dict[str, Any]:
    fingerprint = machine_fingerprint()
    policy = read_license_policy(paths)
    required = bool(policy.get("effective_require_license"))
    policy_tampered = paths.license_policy_file.exists() and not bool(policy.get("policy_hash_valid", True))
    if not paths.license_file.exists():
        return {
            "ok": True,
            "licensed": False,
            "valid": False,
            "status": "license_policy_tampered" if policy_tampered else "missing",
            "reason": "license_policy_tampered" if policy_tampered else "license_file_missing",
            "license_file": str(paths.license_file),
            "license_policy_file": str(paths.license_policy_file),
            "activation_request_file": str(paths.activation_request_file),
            "machine_fingerprint": fingerprint,
            "required": required,
            "enforcement": policy["effective_enforcement"],
            "policy": policy,
        }
    try:
        payload = json.loads(paths.license_file.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return {
            "ok": False,
            "licensed": False,
            "valid": False,
            "status": "unreadable",
            "reason": str(exc),
            "license_file": str(paths.license_file),
            "license_policy_file": str(paths.license_policy_file),
            "activation_request_file": str(paths.activation_request_file),
            "machine_fingerprint": fingerprint,
            "required": required,
            "enforcement": policy["effective_enforcement"],
            "policy": policy,
        }
    status = validate_license_payload(payload, paths=paths)
    if policy_tampered:
        status = {
            "valid": False,
            "reason": "license_policy_tampered",
            "license_id": payload.get("license_id"),
            "policy_file": str(paths.license_policy_file),
        }
    return {
        "ok": bool(status.get("valid")),
        "licensed": bool(status.get("valid")),
        "valid": bool(status.get("valid")),
        "status": status.get("reason"),
        "reason": status.get("reason"),
        "license_file": str(paths.license_file),
        "license_policy_file": str(paths.license_policy_file),
        "activation_request_file": str(paths.activation_request_file),
        "machine_fingerprint": fingerprint,
        "required": required,
        "enforcement": policy["effective_enforcement"],
        "policy": policy,
        "license": status,
    }


def revoke_license(paths: CevitaPaths, *, license_id: str, reason: str = "", actor: str = "issuer") -> dict[str, Any]:
    license_id = str(license_id).strip()
    if not license_id:
        return {"ok": False, "revoked": False, "reason": "missing_license_id"}
    revocations = _load_revocations(paths)
    revoked = [item for item in revocations.get("revoked", []) if isinstance(item, dict)]
    existing = next((item for item in revoked if item.get("license_id") == license_id), None)
    if existing is None:
        revoked.append(
            {
                "license_id": license_id,
                "revoked_at": utc_now(),
                "reason": reason,
                "actor": actor,
            }
        )
    else:
        existing["reason"] = reason or existing.get("reason", "")
        existing["actor"] = actor or existing.get("actor", "issuer")
        existing["updated_at"] = utc_now()
    revocations["revoked"] = revoked
    revocations["updated_at"] = utc_now()
    _write_revocations(paths, revocations)

    ledger = _load_issuer_ledger(paths)
    for item in ledger.get("records", []):
        if isinstance(item, dict) and item.get("license_id") == license_id:
            item["status"] = "revoked"
            item["revoked_at"] = utc_now()
            item["revocation_reason"] = reason
    ledger["updated_at"] = utc_now()
    _write_issuer_ledger(paths, ledger)
    if paths.commercial_ledger_file.exists():
        commercial = _load_commercial_ledger(paths)
        changed = False
        for item in commercial.get("activations", []):
            if isinstance(item, dict) and item.get("license_id") == license_id:
                item["status"] = "revoked"
                item["revoked_at"] = utc_now()
                item["revocation_reason"] = reason
                changed = True
        if changed:
            _write_commercial_ledger(paths, commercial)
    return {
        "ok": True,
        "revoked": True,
        "license_id": license_id,
        "revocation_file": str(paths.license_revocations_file),
        "issuer_ledger_file": str(paths.issuer_ledger_file),
        "commercial_ledger_file": str(paths.commercial_ledger_file) if paths.commercial_ledger_file.exists() else None,
    }


def export_revocations(paths: CevitaPaths) -> dict[str, Any]:
    revocations = _load_revocations(paths)
    return {
        "ok": True,
        "product": PRODUCT,
        "revocation_file": str(paths.license_revocations_file),
        "revocations": revocations,
        "revoked_count": len(revocations.get("revoked", [])),
    }


def sync_revocations(paths: CevitaPaths, *, url: str, timeout: float = 10.0) -> dict[str, Any]:
    if not url.lower().startswith(("http://", "https://")):
        return {"ok": False, "synced": False, "reason": "url_must_be_http_or_https", "url": url}
    request = Request(url, headers={"User-Agent": f"Cevita-license-sync/{__version__}"})
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read(1024 * 1024).decode("utf-8")
    except URLError as exc:
        return {"ok": False, "synced": False, "reason": "fetch_failed", "detail": str(exc), "url": url}
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        return {"ok": False, "synced": False, "reason": "bad_json", "detail": str(exc), "url": url}
    revocations = payload.get("revocations") if isinstance(payload, dict) else None
    if isinstance(revocations, dict) and "revoked" in revocations:
        data = revocations
    elif isinstance(payload, dict) and "revoked" in payload:
        data = payload
    else:
        return {"ok": False, "synced": False, "reason": "bad_revocation_payload", "url": url}
    data.setdefault("version", LICENSE_VERSION)
    data.setdefault("product", PRODUCT)
    if data.get("product") != PRODUCT or not isinstance(data.get("revoked"), list):
        return {"ok": False, "synced": False, "reason": "invalid_revocation_payload", "url": url}
    data["synced_at"] = utc_now()
    data["source_url"] = url
    _write_revocations(paths, data)
    return {
        "ok": True,
        "synced": True,
        "url": url,
        "revocation_file": str(paths.license_revocations_file),
        "revoked_count": len(data.get("revoked", [])),
    }


def issuer_status(paths: CevitaPaths, *, customer: str | None = None) -> dict[str, Any]:
    ledger = _load_issuer_ledger(paths)
    revoked = _revoked_license_ids(paths)
    records = [item for item in ledger.get("records", []) if isinstance(item, dict)]
    if customer:
        records = [item for item in records if item.get("customer") == customer]
    active = [
        item
        for item in records
        if item.get("status") == "active" and item.get("license_id") not in revoked
    ]
    revoked_records = [
        item
        for item in records
        if item.get("status") == "revoked" or item.get("license_id") in revoked
    ]
    active_machines = sorted({str(item.get("machine_fingerprint_short", "")) for item in active if item.get("machine_fingerprint_short")})
    return {
        "ok": True,
        "issuer_ledger_file": str(paths.issuer_ledger_file),
        "revocation_file": str(paths.license_revocations_file),
        "customer": customer,
        "total_records": len(records),
        "active_records": len(active),
        "revoked_records": len(revoked_records),
        "active_machines": active_machines,
        "records": records[-50:],
    }


def enforce_license(paths: CevitaPaths, *, required: bool | None = None) -> dict[str, Any]:
    policy = read_license_policy(paths)
    if required is None:
        required = bool(policy.get("effective_require_license"))
    else:
        required = bool(required) or bool(policy.get("effective_require_license"))
    status = license_status(paths)
    status["required"] = required
    status["enforcement"] = "hard_blocking" if required else "available_not_hard_blocking"
    valid = bool(status.get("valid"))
    policy_tampered = paths.license_policy_file.exists() and not bool(policy.get("policy_hash_valid", True))
    blocked = bool(policy_tampered or (required and not valid))
    return {
        "ok": not blocked,
        "blocked": blocked,
        "required": required,
        "valid": valid,
        "reason": "license_policy_tampered" if policy_tampered else ("license_required_but_invalid" if blocked else status.get("reason", "not_required")),
        "unlock_path": (
            "Generate an activation request on this computer, issue a signed Cevita license for this machine fingerprint, "
            "then install it with license-install."
            if blocked
            else "no license block"
        ),
        "policy": policy,
        "status": status,
    }

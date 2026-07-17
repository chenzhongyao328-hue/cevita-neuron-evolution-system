from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urljoin, urlparse
from urllib.request import Request, urlopen

from . import __version__
from .config import CevitaPaths


PRODUCT = "Cevita"
MANIFEST_VERSION = 1
DEFAULT_MAX_DOWNLOAD_BYTES = 2 * 1024 * 1024 * 1024
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_url(url: str, *, timeout: float, max_bytes: int = 20 * 1024 * 1024) -> bytes:
    parsed = urlparse(url)
    if parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in LOCAL_HOSTS):
        raise ValueError("https is required for remote Cevita update manifests")
    request = Request(url, headers={"User-Agent": f"Cevita-update-client/{__version__}"})
    try:
        with urlopen(request, timeout=timeout) as response:
            length = int(response.headers.get("Content-Length", "0") or 0)
            if length and length > max_bytes:
                raise ValueError(f"response too large: {length} bytes")
            data = response.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise ValueError(f"response exceeds max_bytes={max_bytes}")
            return data
    except HTTPError as exc:
        detail = exc.read(4096).decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} while reading {url}: {detail[:300]}") from exc
    except URLError as exc:
        raise RuntimeError(f"network error while reading {url}: {exc}") from exc


def _parse_manifest_source(source: str, *, timeout: float = 10.0) -> tuple[dict[str, Any], str]:
    value = source.strip()
    if not value:
        raise ValueError("update manifest source is required")
    if value.lower().startswith(("http://", "https://")):
        text = _read_url(value, timeout=timeout).decode("utf-8-sig")
        base_url = value
    elif value.lstrip().startswith("{"):
        text = value
        base_url = ""
    else:
        path = Path(value).expanduser()
        text = path.read_text(encoding="utf-8-sig")
        base_url = path.resolve().as_uri()
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("update manifest must be a JSON object")
    return payload, base_url


def _normalize_version(value: str) -> list[Any]:
    text = str(value or "").strip()
    parts = re.findall(r"\d+|[A-Za-z]+", text)
    normalized: list[Any] = []
    for part in parts:
        normalized.append(int(part) if part.isdigit() else part.lower())
    return normalized or [0]


def _version_compare(left: str, right: str) -> int:
    left_parts = _normalize_version(left)
    right_parts = _normalize_version(right)
    size = max(len(left_parts), len(right_parts))
    for index in range(size):
        left_item = left_parts[index] if index < len(left_parts) else 0
        right_item = right_parts[index] if index < len(right_parts) else 0
        if type(left_item) is type(right_item):
            if left_item < right_item:
                return -1
            if left_item > right_item:
                return 1
            continue
        left_text = str(left_item)
        right_text = str(right_item)
        if left_text < right_text:
            return -1
        if left_text > right_text:
            return 1
    return 0


def is_newer_version(latest_version: str, current_version: str) -> bool:
    return _version_compare(latest_version, current_version) > 0


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_download_url(download_url: str, manifest_source: str) -> str:
    if download_url.lower().startswith(("http://", "https://", "file://")):
        return download_url
    if manifest_source:
        return urljoin(manifest_source, download_url)
    return download_url


def _default_update_dir(paths: CevitaPaths) -> Path:
    d_temp = Path("D:/Temp/Cevita/updates")
    try:
        d_temp.mkdir(parents=True, exist_ok=True)
        return d_temp
    except OSError:
        return paths.home / "updates"


def check_for_update(
    manifest_source: str,
    *,
    current_version: str = __version__,
    timeout: float = 10.0,
) -> dict[str, Any]:
    try:
        manifest, source_base = _parse_manifest_source(manifest_source, timeout=timeout)
    except Exception as exc:
        return {"ok": False, "update_available": False, "reason": "manifest_read_failed", "detail": str(exc)}

    product = str(manifest.get("product", PRODUCT) or PRODUCT)
    latest_version = str(manifest.get("latest_version") or manifest.get("version") or "")
    if product != PRODUCT:
        return {
            "ok": False,
            "update_available": False,
            "reason": "product_mismatch",
            "product": product,
            "expected_product": PRODUCT,
        }
    if not latest_version:
        return {"ok": False, "update_available": False, "reason": "missing_latest_version", "manifest": manifest}

    download_url = str(manifest.get("download_url", "") or "")
    sha256 = str(manifest.get("sha256", "") or "").lower()
    size_bytes = int(manifest.get("size_bytes", 0) or 0)
    if not download_url or not re.fullmatch(r"[0-9a-f]{64}", sha256) or size_bytes <= 0:
        return {
            "ok": False,
            "update_available": False,
            "reason": "manifest_missing_required_integrity",
            "required": ["download_url", "sha256", "size_bytes"],
        }

    min_supported = str(manifest.get("min_supported_version") or "")
    supported = True
    if min_supported:
        supported = _version_compare(current_version, min_supported) >= 0
    update_available = supported and is_newer_version(latest_version, current_version)
    return {
        "ok": True,
        "product": product,
        "current_version": current_version,
        "latest_version": latest_version,
        "update_available": update_available,
        "supported": supported,
        "mandatory": bool(manifest.get("mandatory", False)),
        "min_supported_version": min_supported,
        "download_url": _resolve_download_url(download_url, source_base) if download_url else "",
        "sha256": sha256,
        "size_bytes": size_bytes,
        "package_type": str(manifest.get("package_type", "zip") or "zip"),
        "release_notes": str(manifest.get("release_notes", "") or ""),
        "published_at": str(manifest.get("published_at", "") or ""),
        "manifest": manifest,
    }


def _copy_or_download(download_url: str, destination: Path, *, timeout: float) -> None:
    if download_url.lower().startswith(("http://", "https://")):
        parsed = urlparse(download_url)
        if parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in LOCAL_HOSTS):
            raise ValueError("https is required for remote Cevita update downloads")
        request = Request(download_url, headers={"User-Agent": f"Cevita-update-client/{__version__}"})
        with urlopen(request, timeout=timeout) as response, destination.open("wb") as handle:
            copied = 0
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                copied += len(chunk)
                if copied > DEFAULT_MAX_DOWNLOAD_BYTES:
                    raise ValueError("download exceeds Cevita max update size")
                handle.write(chunk)
        return
    if download_url.lower().startswith("file://"):
        parsed = urlparse(download_url)
        source = Path(unquote(parsed.path.lstrip("/"))) if parsed.netloc == "" else Path(f"//{parsed.netloc}{unquote(parsed.path)}")
    else:
        source = Path(download_url).expanduser()
    shutil.copy2(source, destination)


def download_update(
    paths: CevitaPaths,
    manifest_source: str,
    *,
    out_dir: str | None = None,
    current_version: str = __version__,
    timeout: float = 30.0,
) -> dict[str, Any]:
    status = check_for_update(manifest_source, current_version=current_version, timeout=timeout)
    if not status.get("ok"):
        return {**status, "downloaded": False}
    if not status.get("update_available"):
        return {**status, "downloaded": False, "reason": "already_current_or_unsupported"}
    download_url = str(status.get("download_url", "") or "")
    if not download_url:
        return {**status, "ok": False, "downloaded": False, "reason": "missing_download_url"}

    target_dir = Path(out_dir).expanduser() if out_dir else _default_update_dir(paths)
    target_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(download_url.split("?", 1)[0]).suffix or ".zip"
    safe_version = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(status["latest_version"]))
    destination = target_dir / f"Cevita_update_{safe_version}{suffix}"
    try:
        _copy_or_download(download_url, destination, timeout=timeout)
        actual_size = destination.stat().st_size
        expected_size = int(status.get("size_bytes", 0) or 0)
        if actual_size != expected_size:
            destination.unlink(missing_ok=True)
            return {
                **status,
                "ok": False,
                "downloaded": False,
                "reason": "size_mismatch",
                "expected_size_bytes": expected_size,
                "actual_size_bytes": actual_size,
            }
        actual_sha256 = _sha256_file(destination)
        expected_sha256 = str(status.get("sha256", "") or "")
        if actual_sha256.lower() != expected_sha256.lower():
            destination.unlink(missing_ok=True)
            return {
                **status,
                "ok": False,
                "downloaded": False,
                "reason": "sha256_mismatch",
                "expected_sha256": expected_sha256,
                "actual_sha256": actual_sha256,
            }
        return {
            **status,
            "ok": True,
            "downloaded": True,
            "update_file": str(destination),
            "actual_size_bytes": actual_size,
            "actual_sha256": actual_sha256,
        }
    except Exception as exc:
        return {**status, "ok": False, "downloaded": False, "reason": "download_failed", "detail": str(exc)}


def write_update_manifest(
    *,
    package_path: str,
    version: str,
    download_url: str,
    out: str,
    product: str = PRODUCT,
    mandatory: bool = False,
    min_supported_version: str = "",
    release_notes: str = "",
    package_type: str = "zip",
) -> dict[str, Any]:
    package = Path(package_path).expanduser()
    if not package.exists():
        return {"ok": False, "written": False, "reason": "package_not_found", "package_path": str(package)}
    manifest = {
        "manifest_version": MANIFEST_VERSION,
        "product": product,
        "latest_version": version,
        "download_url": download_url,
        "sha256": _sha256_file(package),
        "size_bytes": package.stat().st_size,
        "package_type": package_type,
        "mandatory": bool(mandatory),
        "min_supported_version": min_supported_version,
        "release_notes": release_notes,
        "published_at": utc_now(),
    }
    out_path = Path(out).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8-sig", newline="\n")
    return {"ok": True, "written": True, "manifest_file": str(out_path), "manifest": manifest}

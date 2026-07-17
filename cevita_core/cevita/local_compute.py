from __future__ import annotations

"""Local compute policy for Cevita.

The resident process must be honest about what compute is actually used.
CPU metadata/rule work is always available. GPU work is optional and requires
owner consent, an idle machine, and a real local model backend such as
Ollama, llama.cpp, ONNX Runtime GPU or DirectML. Hardware runtimes such as
CUDA or Metal are reported as accelerators, but they do not by themselves
mean that Cevita is using the GPU for learning.
"""

import ctypes
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from .config import CevitaPaths


LOCAL_COMPUTE_VERSION = "0.3.20-idle-gpu-policy-party-table-guard"

DEFAULT_IDLE_POLICY: dict[str, Any] = {
    "enabled": True,
    "min_idle_seconds": 600,
    "resident_interval_seconds": 900,
    "gpu_cycle_interval_seconds": 3600,
    "require_ac_power": False,
    "max_gpu_utilization_percent": 25,
    "max_gpu_temperature_c": 78,
    "allowed_gpu_tasks": [
        "local_embedding_index",
        "visual_layout_quality_check",
        "ocr_layout_signal",
        "small_local_model_assist",
    ],
}


def _run(command: list[str], *, timeout: int = 4) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            command,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
            timeout=timeout,
        )
    except Exception:
        return None


def detect_gpu_names() -> list[str]:
    system = platform.system().lower()
    if system == "windows":
        proc = _run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name",
            ]
        )
        if proc and proc.stdout:
            return [line.strip() for line in proc.stdout.splitlines() if line.strip()][:8]
    elif system == "darwin":
        proc = _run(
            [
                "sh",
                "-lc",
                "system_profiler SPDisplaysDataType 2>/dev/null | awk -F': ' '/Chipset Model|Metal Support|VRAM/ {print $2}'",
            ]
        )
        if proc and proc.stdout:
            return [line.strip() for line in proc.stdout.splitlines() if line.strip()][:8]
    else:
        proc = _run(["sh", "-lc", "command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L || true"])
        if proc and proc.stdout:
            return [line.strip() for line in proc.stdout.splitlines() if line.strip()][:8]
    return []


def _windows_idle_seconds() -> float | None:
    class LastInputInfo(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

    try:
        info = LastInputInfo()
        info.cbSize = ctypes.sizeof(LastInputInfo)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):  # type: ignore[attr-defined]
            return None
        tick_count = ctypes.windll.kernel32.GetTickCount()  # type: ignore[attr-defined]
        return max(0.0, (int(tick_count) - int(info.dwTime)) / 1000.0)
    except Exception:
        return None


def _power_status() -> dict[str, Any]:
    if platform.system().lower() != "windows":
        return {"known": False, "ac_online": None, "reason": "unsupported_platform"}

    class SystemPowerStatus(ctypes.Structure):
        _fields_ = [
            ("ACLineStatus", ctypes.c_byte),
            ("BatteryFlag", ctypes.c_byte),
            ("BatteryLifePercent", ctypes.c_byte),
            ("SystemStatusFlag", ctypes.c_byte),
            ("BatteryLifeTime", ctypes.c_ulong),
            ("BatteryFullLifeTime", ctypes.c_ulong),
        ]

    try:
        status = SystemPowerStatus()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):  # type: ignore[attr-defined]
            return {"known": False, "ac_online": None, "reason": "api_failed"}
        return {
            "known": True,
            "ac_online": int(status.ACLineStatus) == 1,
            "battery_percent": None if int(status.BatteryLifePercent) == 255 else int(status.BatteryLifePercent),
        }
    except Exception as exc:  # noqa: BLE001
        return {"known": False, "ac_online": None, "reason": str(exc)}


def _nvidia_runtime() -> dict[str, Any]:
    if not shutil.which("nvidia-smi"):
        return {"available": False, "reason": "nvidia-smi_not_found"}
    proc = _run(
        [
            "nvidia-smi",
            "--query-gpu=utilization.gpu,temperature.gpu",
            "--format=csv,noheader,nounits",
        ],
        timeout=3,
    )
    if not proc or proc.returncode != 0:
        return {"available": True, "stats_known": False, "reason": "nvidia-smi_query_failed"}
    stats = []
    for line in proc.stdout.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) < 2:
            continue
        try:
            stats.append({"utilization_percent": int(parts[0]), "temperature_c": int(parts[1])})
        except ValueError:
            continue
    return {"available": True, "stats_known": bool(stats), "stats": stats}


def _onnxruntime_gpu_backend() -> dict[str, Any]:
    if importlib.util.find_spec("onnxruntime") is None:
        return {"available": False, "reason": "onnxruntime_not_installed"}
    try:
        import onnxruntime as ort  # type: ignore[import-not-found]

        providers = list(ort.get_available_providers())
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "reason": f"provider_check_failed: {exc}"}
    gpu_providers = [
        provider
        for provider in providers
        if provider in {"CUDAExecutionProvider", "DmlExecutionProvider", "CoreMLExecutionProvider"}
    ]
    return {
        "available": bool(gpu_providers),
        "providers": providers,
        "gpu_providers": gpu_providers,
    }


def detect_local_backends() -> dict[str, Any]:
    backends: dict[str, Any] = {}
    ollama = shutil.which("ollama")
    backends["ollama"] = {"available": bool(ollama), "path": ollama or ""}
    llama = shutil.which("llama-cli") or shutil.which("llama-server")
    backends["llama_cpp"] = {"available": bool(llama), "path": llama or ""}
    backends["onnxruntime_gpu"] = _onnxruntime_gpu_backend()
    system = platform.system().lower()
    backends["directml"] = {
        "available": importlib.util.find_spec("onnxruntime_directml") is not None,
    }
    accelerators = {
        "cuda_runtime": _nvidia_runtime(),
        "metal_runtime": {"available": system == "darwin"},
    }
    available = [
        name
        for name, payload in backends.items()
        if isinstance(payload, dict) and bool(payload.get("available"))
    ]
    return {
        "available": bool(available),
        "available_backends": available,
        "backends": backends,
        "accelerators": accelerators,
    }


def _merged_idle_policy(policy: dict[str, Any] | None) -> dict[str, Any]:
    compute = (policy or {}).get("local_compute", {}) if isinstance(policy, dict) else {}
    idle = dict(DEFAULT_IDLE_POLICY)
    if isinstance(compute.get("idle_policy"), dict):
        idle.update(compute["idle_policy"])
    return idle


def local_compute_status(
    paths: CevitaPaths | None = None,
    *,
    policy: dict[str, Any] | None = None,
    last_gpu_cycle_at: str | None = None,
) -> dict[str, Any]:
    del paths  # reserved for future backend model paths
    compute = (policy or {}).get("local_compute", {}) if isinstance(policy, dict) else {}
    idle_policy = _merged_idle_policy(policy)
    gpus = detect_gpu_names()
    backends = detect_local_backends()
    idle_seconds = _windows_idle_seconds() if platform.system().lower() == "windows" else None
    power = _power_status()

    idle_ok = idle_seconds is None or idle_seconds >= float(idle_policy.get("min_idle_seconds", 600))
    ac_required = bool(idle_policy.get("require_ac_power", False))
    ac_ok = True if not ac_required else (power.get("known") is False or power.get("ac_online") is True)

    nvidia = backends.get("accelerators", {}).get("cuda_runtime", {})
    gpu_stats = nvidia.get("stats", []) if isinstance(nvidia, dict) else []
    gpu_util_ok = True
    gpu_temp_ok = True
    if gpu_stats:
        max_util = int(idle_policy.get("max_gpu_utilization_percent", 25))
        max_temp = int(idle_policy.get("max_gpu_temperature_c", 78))
        gpu_util_ok = all(int(item.get("utilization_percent", 100)) <= max_util for item in gpu_stats)
        gpu_temp_ok = all(int(item.get("temperature_c", 999)) <= max_temp for item in gpu_stats)

    gpu_allowed = bool(compute.get("gpu_idle_learning_allowed", False))
    gpu_backend_available = bool(backends.get("available"))
    gpu_backend_active = bool(gpus) and gpu_allowed and idle_ok and ac_ok and gpu_util_ok and gpu_temp_ok and gpu_backend_available

    reason_parts: list[str] = []
    if not gpus:
        reason_parts.append("no_gpu_detected")
    if not gpu_allowed:
        reason_parts.append("owner_has_not_allowed_idle_gpu_learning")
    if not gpu_backend_available:
        reason_parts.append("no_local_gpu_backend")
    if not idle_ok:
        reason_parts.append("computer_not_idle_enough")
    if not ac_ok:
        reason_parts.append("ac_power_required")
    if not gpu_util_ok:
        reason_parts.append("gpu_busy")
    if not gpu_temp_ok:
        reason_parts.append("gpu_too_hot")

    return {
        "ok": True,
        "version": LOCAL_COMPUTE_VERSION,
        "token_free": True,
        "cpu_resident_active": True,
        "cpu_count": os.cpu_count() or 1,
        "cpu_tasks": [
            "metadata_indexing",
            "rule_scoring",
            "memory_tree_growth",
            "quality_gate_evidence",
            "problem_loop_updates",
        ],
        "gpu_detected": bool(gpus),
        "gpu_names": gpus,
        "gpu_idle_learning_allowed": gpu_allowed,
        "gpu_backend_available": gpu_backend_available,
        "gpu_backend_active": gpu_backend_active,
        "gpu_detected_only": bool(gpus) and not gpu_backend_active,
        "backends": backends,
        "idle": {
            "policy": idle_policy,
            "idle_seconds": idle_seconds,
            "idle_ok": idle_ok,
            "power": power,
            "last_gpu_cycle_at": last_gpu_cycle_at,
            "eligible": gpu_backend_active,
            "blocked_reasons": reason_parts,
        },
        "mode": "cpu_resident_plus_idle_gpu_backend" if gpu_backend_active else "cpu_resident_only_gpu_detected_or_waiting",
        "default_engine": "local-symbolic-memory-model",
        "gpu_engine": "optional-idle-local-backend" if gpu_backend_active else "inactive",
        "truth_boundary": (
            "CPU is used for resident metadata, rules, scoring and wisdom-tree growth. "
            "GPU is used only when owner consent, idle-state checks and a real local backend are all present; "
            "otherwise GPU is reported as detected but inactive."
        ),
    }


def write_local_compute_report(paths: CevitaPaths, payload: dict[str, Any]) -> str:
    report_dir = paths.reports / "local_compute"
    report_dir.mkdir(parents=True, exist_ok=True)
    latest = report_dir / "local_compute_latest.json"
    latest.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    stamped = report_dir / f"local_compute_{int(time.time())}.json"
    stamped.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return str(latest)

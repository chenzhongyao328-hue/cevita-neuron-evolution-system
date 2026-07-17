from __future__ import annotations

import csv
import io
import json
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import CevitaPaths
from .store import CevitaStore


WATCH_TERMS = [
    "powershell",
    "cmd.exe",
    "pwsh",
    "wscript",
    "cscript",
    "sogou",
    "douyin",
    "tiktok",
    "codex",
    "cevita",
    "cevita",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _run_text(command: list[str], timeout: int = 25) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            command,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except Exception as exc:
        return 1, "", str(exc)


def _load_scheduled_tasks() -> tuple[list[dict[str, str]], str]:
    if platform.system().lower() != "windows":
        return [], "scheduled task scan is only available on Windows"
    code, stdout, stderr = _run_text(["schtasks.exe", "/query", "/fo", "csv", "/v"])
    if code != 0:
        return [], stderr.strip() or "schtasks failed"
    rows = list(csv.DictReader(io.StringIO(stdout)))
    return [{str(k): str(v) for k, v in row.items()} for row in rows], ""


def _task_blob(task: dict[str, str]) -> str:
    return "\n".join(f"{key}: {value}" for key, value in task.items()).lower()


def _looks_frequent(blob: str) -> bool:
    return any(token in blob for token in ["1 minute", "every 1", "每 1", "1 分钟", "一分钟", "minute"])


def _task_name(task: dict[str, str]) -> str:
    for key in ["TaskName", "Task Name", "任务名", "任务名称"]:
        if task.get(key):
            return task[key]
    return next((value for key, value in task.items() if "name" in key.lower() or "任务" in key), "")


def _task_to_public(task: dict[str, str]) -> dict[str, Any]:
    interesting: dict[str, str] = {}
    for key, value in task.items():
        lower = key.lower()
        if any(token in lower for token in ["task", "任务", "status", "状态", "schedule", "计划", "time", "时间", "run", "执行", "result", "结果"]):
            interesting[key] = value
    return interesting or task


def _startup_run_entries() -> list[dict[str, str]]:
    if platform.system().lower() != "windows":
        return []
    entries: list[dict[str, str]] = []
    try:
        import winreg

        locations = [
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", "HKCU Run"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run", "HKLM Run"),
        ]
        for hive, subkey, label in locations:
            try:
                with winreg.OpenKey(hive, subkey) as key:
                    index = 0
                    while True:
                        try:
                            name, value, _ = winreg.EnumValue(key, index)
                        except OSError:
                            break
                        entries.append({"location": label, "name": str(name), "command": str(value)})
                        index += 1
            except OSError:
                continue
    except Exception:
        return entries
    return entries


def audit_system_noise(paths: CevitaPaths, *, write_report: bool = True) -> dict[str, Any]:
    store = CevitaStore(paths)
    store.init()
    tasks, task_error = _load_scheduled_tasks()
    suspicious_tasks: list[dict[str, Any]] = []
    frequent_tasks: list[dict[str, Any]] = []
    for task in tasks:
        blob = _task_blob(task)
        if any(term in blob for term in WATCH_TERMS):
            suspicious_tasks.append(_task_to_public(task))
        if _looks_frequent(blob):
            frequent_tasks.append(_task_to_public(task))

    startup_entries = _startup_run_entries()
    suspicious_startup = [
        entry
        for entry in startup_entries
        if any(term in (entry.get("name", "") + "\n" + entry.get("command", "")).lower() for term in WATCH_TERMS)
    ]
    result = {
        "ok": True,
        "checked_at": utc_now(),
        "platform": platform.platform(),
        "scheduled_task_count": len(tasks),
        "scheduled_task_error": task_error,
        "suspicious_task_count": len(suspicious_tasks),
        "frequent_task_count": len(frequent_tasks),
        "suspicious_tasks": suspicious_tasks[:50],
        "frequent_tasks": frequent_tasks[:50],
        "startup_entry_count": len(startup_entries),
        "suspicious_startup_entries": suspicious_startup[:50],
        "interpretation": (
            "Use this report to identify scheduled tasks or startup entries that may cause short black/blue command windows. "
            "Cevita reports evidence first; disabling anything should remain a separate user-authorized action."
        ),
    }

    report_path: Path | None = None
    if write_report:
        paths.system_diagnostics.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        report_path = paths.system_diagnostics / f"system_noise_{stamp}.json"
        latest = paths.system_diagnostics / "system_noise_latest.json"
        text = json.dumps(result, ensure_ascii=False, indent=2)
        report_path.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        latest.write_text(text + "\n", encoding="utf-8-sig", newline="\n")
        result["report_path"] = str(report_path)
        result["latest_report_path"] = str(latest)

    audit_id = store.write_audit(
        event="system_noise.audit",
        action="system.settings",
        target=str(paths.home),
        risk_level="L2",
        result="ok",
        reason="Cevita system noise diagnostics completed without changing settings",
        evidence=[str(report_path)] if report_path else [],
    )
    result["audit_id"] = audit_id
    return result


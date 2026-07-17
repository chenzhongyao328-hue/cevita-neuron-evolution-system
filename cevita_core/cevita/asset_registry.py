from __future__ import annotations

import json
import glob
import os
import platform
import re
import shutil
import subprocess
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import CevitaPaths
from .store import MemoryRecord, CevitaStore


KNOWN_COMMANDS: list[dict[str, Any]] = [
    {
        "name": "FreeCAD",
        "category": "cad",
        "commands": ["FreeCAD", "FreeCAD.exe", "freecad"],
        "aliases": ["CAD", "3D", "room design", "architecture"],
        "tags": ["cad", "3d", "design"],
    },
    {
        "name": "FreeCAD Command",
        "category": "cad",
        "commands": ["FreeCADCmd", "FreeCADCmd.exe", "freecadcmd"],
        "aliases": ["FreeCADCmd", "CAD script"],
        "tags": ["cad", "automation"],
    },
    {
        "name": "WPS Office",
        "category": "office",
        "commands": ["wps", "wps.exe", "wpp", "wpp.exe", "et", "et.exe"],
        "aliases": ["WPS", "Word", "PowerPoint", "Excel"],
        "tags": ["document", "presentation", "spreadsheet"],
    },
    {
        "name": "Google Chrome",
        "category": "browser",
        "commands": ["chrome", "chrome.exe"],
        "aliases": ["Chrome", "browser"],
        "tags": ["browser", "web"],
    },
    {
        "name": "Python",
        "category": "runtime",
        "commands": ["python", "python.exe"],
        "aliases": ["Python runtime"],
        "tags": ["runtime", "script"],
        "version_args": ["--version"],
    },
    {
        "name": "Node.js",
        "category": "runtime",
        "commands": ["node", "node.exe"],
        "aliases": ["Node", "JavaScript runtime"],
        "tags": ["runtime", "javascript"],
        "version_args": ["--version"],
    },
    {
        "name": "Git",
        "category": "developer-tool",
        "commands": ["git", "git.exe"],
        "aliases": ["Git CLI"],
        "tags": ["git", "version-control"],
        "version_args": ["--version"],
    },
]


COMMON_WINDOWS_PATHS: list[dict[str, Any]] = [
    {
        "name": "FreeCAD",
        "category": "cad",
        "patterns": [
            r"C:\Program Files\FreeCAD*\bin\FreeCAD.exe",
            r"C:\Program Files\FreeCAD*\bin\FreeCADCmd.exe",
            r"C:\Program Files (x86)\FreeCAD*\bin\FreeCAD.exe",
        ],
        "aliases": ["CAD", "3D", "room design", "architecture"],
        "tags": ["cad", "3d", "design"],
    },
    {
        "name": "Google Chrome",
        "category": "browser",
        "patterns": [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ],
        "aliases": ["Chrome", "browser"],
        "tags": ["browser", "web"],
    },
    {
        "name": "WPS Office",
        "category": "office",
        "patterns": [
            r"C:\Program Files\Kingsoft\WPS Office*\office6\wps.exe",
            r"C:\Program Files (x86)\Kingsoft\WPS Office*\office6\wps.exe",
            r"C:\Users\*\AppData\Local\Kingsoft\WPS Office*\office6\wps.exe",
        ],
        "aliases": ["WPS", "Word", "PowerPoint", "Excel"],
        "tags": ["document", "presentation", "spreadsheet"],
    },
]


@dataclass
class SoftwareAsset:
    id: str
    name: str
    category: str
    executable_path: str = ""
    aliases: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    version: str = ""
    status: str = "active"
    source: str = "manual"
    notes: str = ""
    detected_at: str = ""
    last_seen_at: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def asset_id(name: str, executable_path: str = "") -> str:
    basis = f"{name}|{executable_path}".strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "asset"
    return f"asset-{slug}-{uuid.uuid5(uuid.NAMESPACE_URL, basis).hex[:8]}"


def load_assets(paths: CevitaPaths) -> list[SoftwareAsset]:
    if not paths.software_assets.exists():
        return []
    raw = json.loads(paths.software_assets.read_text(encoding="utf-8-sig"))
    assets: list[SoftwareAsset] = []
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict) and item.get("name"):
            asset = SoftwareAsset(
                    id=str(item.get("id") or asset_id(str(item.get("name")), str(item.get("executable_path", "")))),
                    name=str(item.get("name", "")),
                    category=str(item.get("category", "tool")),
                    executable_path=str(item.get("executable_path", "")),
                    aliases=[str(x) for x in item.get("aliases", []) if str(x).strip()],
                    tags=[str(x) for x in item.get("tags", []) if str(x).strip()],
                    version=str(item.get("version", "")),
                    status=str(item.get("status", "active")),
                    source=str(item.get("source", "manual")),
                    notes=str(item.get("notes", "")),
                    detected_at=str(item.get("detected_at", "")),
                    last_seen_at=str(item.get("last_seen_at", "")),
                    metadata=item.get("metadata") if isinstance(item.get("metadata"), dict) else {},
                )
            if asset.executable_path and not _is_launchable_path(asset.executable_path):
                asset.status = "known"
            assets.append(asset)
    return assets


def save_assets(paths: CevitaPaths, assets: list[SoftwareAsset]) -> None:
    paths.software_assets.parent.mkdir(parents=True, exist_ok=True)
    payload = [asdict(asset) for asset in sorted(assets, key=lambda item: (item.category, item.name, item.executable_path))]
    paths.software_assets.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8-sig",
        newline="\n",
    )


def _version_from_command(executable: str, args: list[str]) -> str:
    if not args:
        return ""
    try:
        result = subprocess.run(
            [executable, *args],
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=4,
        )
    except Exception:
        return ""
    text = (result.stdout or result.stderr or "").strip()
    return text.splitlines()[0][:160] if text else ""


def _file_metadata(path: str) -> dict[str, Any]:
    if not path:
        return {}
    p = Path(path)
    try:
        stat = p.stat()
    except OSError:
        return {}
    return {
        "size_bytes": stat.st_size,
        "modified_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(timespec="seconds"),
    }


def _is_launchable_path(path: str) -> bool:
    if not path:
        return False
    p = Path(path)
    if not p.exists() or not p.is_file():
        return False
    if platform.system().lower() == "windows":
        lowered = str(p).lower()
        if "package cache" in lowered:
            return False
        return p.suffix.lower() in {".exe", ".cmd", ".bat", ".ps1"}
    return os.access(path, os.X_OK)


def _asset_from_path(
    *,
    name: str,
    category: str,
    executable_path: str,
    aliases: list[str],
    tags: list[str],
    source: str,
    version: str = "",
    notes: str = "",
    metadata: dict[str, Any] | None = None,
) -> SoftwareAsset:
    now = utc_now()
    metadata = {**_file_metadata(executable_path), **(metadata or {})}
    return SoftwareAsset(
        id=asset_id(name, executable_path),
        name=name,
        category=category,
        executable_path=executable_path,
        aliases=aliases,
        tags=tags,
        version=version,
        status="active" if _is_launchable_path(executable_path) else "known",
        source=source,
        notes=notes,
        detected_at=now,
        last_seen_at=now,
        metadata=metadata,
    )


def _scan_path_commands() -> list[SoftwareAsset]:
    found: list[SoftwareAsset] = []
    for spec in KNOWN_COMMANDS:
        seen_paths: set[str] = set()
        for command in spec["commands"]:
            executable = shutil.which(command)
            if not executable:
                continue
            executable = str(Path(executable).resolve())
            if executable in seen_paths:
                continue
            seen_paths.add(executable)
            version = _version_from_command(executable, spec.get("version_args", []))
            found.append(
                _asset_from_path(
                    name=spec["name"],
                    category=spec["category"],
                    executable_path=executable,
                    aliases=list(spec.get("aliases", [])),
                    tags=list(spec.get("tags", [])),
                    source="path-scan",
                    version=version,
                    metadata={"command": command},
                )
            )
    return found


def _scan_common_windows_paths() -> list[SoftwareAsset]:
    if platform.system().lower() != "windows":
        return []
    found: list[SoftwareAsset] = []
    for spec in COMMON_WINDOWS_PATHS:
        seen_paths: set[str] = set()
        for pattern in spec["patterns"]:
            if "*" in pattern:
                for match in glob.glob(pattern):
                    p = Path(match)
                    if p.exists():
                        seen_paths.add(str(p.resolve()))
                continue
            p = Path(pattern)
            if p.exists():
                seen_paths.add(str(p.resolve()))
        for path in sorted(seen_paths):
            found.append(
                _asset_from_path(
                    name=spec["name"],
                    category=spec["category"],
                    executable_path=path,
                    aliases=list(spec.get("aliases", [])),
                    tags=list(spec.get("tags", [])),
                    source="known-path-scan",
                )
            )
    return found


def _scan_registry_uninstall() -> list[SoftwareAsset]:
    if platform.system().lower() != "windows":
        return []
    try:
        import winreg  # type: ignore
    except Exception:
        return []

    interesting = {
        "freecad": ("FreeCAD", "cad", ["CAD", "3D"], ["cad", "3d", "design"]),
        "wps": ("WPS Office", "office", ["WPS", "Word", "PowerPoint", "Excel"], ["office", "document"]),
        "google chrome": ("Google Chrome", "browser", ["Chrome"], ["browser", "web"]),
        "node.js": ("Node.js", "runtime", ["Node"], ["runtime", "javascript"]),
        "python": ("Python", "runtime", ["Python"], ["runtime", "script"]),
        "git": ("Git", "developer-tool", ["Git CLI"], ["git", "version-control"]),
    }
    roots = [
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    found: list[SoftwareAsset] = []
    for root, subkey in roots:
        try:
            key = winreg.OpenKey(root, subkey)
        except OSError:
            continue
        with key:
            for index in range(winreg.QueryInfoKey(key)[0]):
                try:
                    child_name = winreg.EnumKey(key, index)
                    child = winreg.OpenKey(key, child_name)
                except OSError:
                    continue
                with child:
                    try:
                        display_name = str(winreg.QueryValueEx(child, "DisplayName")[0])
                    except OSError:
                        continue
                    lower = display_name.lower()
                    matched = next((value for token, value in interesting.items() if token in lower), None)
                    if not matched:
                        continue
                    name, category, aliases, tags = matched
                    install_location = ""
                    display_icon = ""
                    display_version = ""
                    for value_name, target in [("InstallLocation", "install"), ("DisplayIcon", "icon"), ("DisplayVersion", "version")]:
                        try:
                            value = str(winreg.QueryValueEx(child, value_name)[0])
                        except OSError:
                            value = ""
                        if target == "install":
                            install_location = value
                        elif target == "icon":
                            display_icon = value.split(",")[0].strip('"')
                        else:
                            display_version = value
                    executable_path = display_icon if display_icon and _is_launchable_path(display_icon) else ""
                    found.append(
                        _asset_from_path(
                            name=name,
                            category=category,
                            executable_path=executable_path,
                            aliases=aliases,
                            tags=tags,
                            source="windows-uninstall-registry",
                            version=display_version,
                            notes=display_name,
                            metadata={"install_location": install_location},
                        )
                    )
    return found


def merge_assets(existing: list[SoftwareAsset], incoming: list[SoftwareAsset]) -> list[SoftwareAsset]:
    by_key: dict[str, SoftwareAsset] = {}
    for asset in existing:
        key = asset.executable_path.lower() if asset.executable_path else asset.id
        by_key[key] = asset
    for asset in incoming:
        key = asset.executable_path.lower() if asset.executable_path else asset.id
        previous = by_key.get(key)
        if previous:
            previous.name = asset.name or previous.name
            previous.category = asset.category or previous.category
            previous.version = asset.version or previous.version
            previous.status = asset.status
            previous.last_seen_at = utc_now()
            previous.aliases = sorted(set(previous.aliases + asset.aliases))
            previous.tags = sorted(set(previous.tags + asset.tags))
            previous.source = asset.source or previous.source
            previous.notes = asset.notes or previous.notes
            previous.metadata = {**previous.metadata, **asset.metadata}
        else:
            by_key[key] = asset
    return list(by_key.values())


def scan_software_assets(paths: CevitaPaths, store: CevitaStore | None = None, write_memory: bool = True) -> dict[str, Any]:
    existing = load_assets(paths)
    incoming = [
        *_scan_path_commands(),
        *_scan_common_windows_paths(),
        *_scan_registry_uninstall(),
    ]
    merged = merge_assets(existing, incoming)
    save_assets(paths, merged)
    active = [asset for asset in merged if asset.status == "active"]
    audit_id = None
    memory_id = None
    if store:
        audit_id = store.write_audit(
            event="software_assets.scan",
            action="system.self_check",
            target=str(paths.software_assets),
            risk_level="L0",
            result="ok",
            reason=f"scanned {len(active)} active software assets",
            evidence=[asset.name for asset in active[:20]],
        )
        if write_memory:
            names = ", ".join(f"{asset.name} ({asset.category})" for asset in active[:12]) or "none detected"
            memory_id = store.add_memory(
                MemoryRecord(
                    type="fact",
                    project="cevita",
                    text=f"Cevita software asset scan detected {len(active)} active local tools: {names}. Registry: {paths.software_assets}",
                    source="software-asset-scan",
                    confidence=0.9,
                    metadata={"asset_count": len(active), "registry": str(paths.software_assets)},
                )
            )
    return {
        "ok": True,
        "registry": str(paths.software_assets),
        "detected_count": len(incoming),
        "asset_count": len(merged),
        "active_count": len(active),
        "assets": [asdict(asset) for asset in merged],
        "audit_id": audit_id,
        "memory_id": memory_id,
    }


def register_software_asset(
    paths: CevitaPaths,
    store: CevitaStore | None,
    *,
    name: str,
    category: str = "tool",
    executable_path: str = "",
    aliases: list[str] | None = None,
    tags: list[str] | None = None,
    version: str = "",
    notes: str = "",
    source: str = "manual",
) -> dict[str, Any]:
    asset = _asset_from_path(
        name=name,
        category=category,
        executable_path=executable_path,
        aliases=aliases or [],
        tags=tags or [],
        source=source,
        version=version,
        notes=notes,
    )
    merged = merge_assets(load_assets(paths), [asset])
    save_assets(paths, merged)
    audit_id = None
    memory_id = None
    if store:
        audit_id = store.write_audit(
            event="software_assets.register",
            action="memory.add",
            target=asset.id,
            risk_level="L1",
            result="ok",
            reason=f"registered software asset {asset.name}",
            evidence=[asset.executable_path],
        )
        memory_id = store.add_memory(
            MemoryRecord(
                type="fact",
                project="cevita",
                text=f"Software asset registered: {asset.name} ({asset.category}) at {asset.executable_path or 'path not set'}. Notes: {notes}",
                source=source,
                confidence=0.9,
                metadata=asdict(asset),
            )
        )
    return {"ok": True, "asset": asdict(asset), "audit_id": audit_id, "memory_id": memory_id}


def search_software_assets(paths: CevitaPaths, query: str = "", category: str | None = None, limit: int = 10) -> dict[str, Any]:
    assets = load_assets(paths)
    q = query.strip().lower()
    results: list[SoftwareAsset] = []
    for asset in assets:
        if category and asset.category.lower() != category.lower():
            continue
        haystack = " ".join(
            [
                asset.name,
                asset.category,
                asset.executable_path,
                asset.notes,
                " ".join(asset.aliases),
                " ".join(asset.tags),
            ]
        ).lower()
        if not q or q in haystack:
            results.append(asset)
    results = sorted(results, key=lambda item: (item.status != "active", item.category, item.name))[:limit]
    return {"ok": True, "query": query, "category": category, "results": [asdict(asset) for asset in results]}


def startup_asset_summary(paths: CevitaPaths, task_text: str = "", limit: int = 6) -> list[str]:
    query = ""
    lowered = task_text.lower()
    if any(token in lowered for token in ["cad", "freecad", "room", "drawing", "3d", "房间", "图纸", "立面"]):
        query = "cad"
    elif any(token in lowered for token in ["ppt", "word", "docx", "wps", "presentation", "文档", "文件"]):
        query = "office"
    result = search_software_assets(paths, query=query, limit=limit)
    lines: list[str] = []
    for asset in result["results"]:
        path = asset.get("executable_path") or "path not set"
        version = f", version: {asset['version']}" if asset.get("version") else ""
        lines.append(f"- {asset['name']} [{asset['category']}] {asset['status']}: {path}{version}")
    return lines


def audit_asset_registry(paths: CevitaPaths) -> dict[str, Any]:
    assets = load_assets(paths)
    active = [asset for asset in assets if asset.status == "active"]
    return {
        "ok": paths.software_assets.exists(),
        "registry": str(paths.software_assets),
        "asset_count": len(assets),
        "active_count": len(active),
        "categories": sorted(set(asset.category for asset in assets)),
    }


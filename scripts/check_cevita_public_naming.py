from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


PUBLIC_FILES = [
    "INSTALL_FOR_TESTERS.md",
    "core/pyproject.toml",
    "core/cevita/__init__.py",
    "core/cevita/store.py",
    "core/cevita/mcp_server.py",
    "core/cevita/quality_gate.py",
    "core/tests/smoke_test.py",
    "core/tests/mcp_smoke_test.py",
]

OPTIONAL_PUBLIC_FILES = [
    "plugins/cevita/README.md",
    "plugins/cevita/.codex-plugin/plugin.json",
    "plugins/cevita/.mcp.json",
    "plugins/cevita/scripts/install_cevita.ps1",
    "plugins/cevita/scripts/upgrade_cleanup.ps1",
    "plugins/cevita/scripts/collect_cevita_diagnostics.ps1",
    "plugins/cevita/skills/cevita-startup/SKILL.md",
    "plugins/cevita/skills/cevita-orchestrator/SKILL.md",
    "plugins/cevita/skills/lesson-capture/SKILL.md",
    "plugins/cevita/skills/project-memory/SKILL.md",
    "plugins/cevita/skills/quality-gate/SKILL.md",
    "plugins/cevita/skills/cleanup-steward/SKILL.md",
]

OLD_ENGLISH_NAME = "smart" + "brain"
OLD_CHINESE_NAME = "\u667a\u8111"

FORBIDDEN_PATTERNS = [
    re.compile(OLD_ENGLISH_NAME, re.IGNORECASE),
    re.compile(r"smart\s+brain", re.IGNORECASE),
    re.compile(OLD_CHINESE_NAME),
]


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def scan_file(path: Path) -> list[dict[str, object]]:
    hits: list[dict[str, object]] = []
    text = read_text(path)
    for line_number, line in enumerate(text.splitlines(), start=1):
        for pattern in FORBIDDEN_PATTERNS:
            match = pattern.search(line)
            if match:
                hits.append(
                    {
                        "file": str(path),
                        "line": line_number,
                        "pattern": pattern.pattern,
                        "text": line.strip(),
                    }
                )
    return hits


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check public Cevita package materials for Cevita-only product naming."
    )
    parser.add_argument("--root", default=".", help="Project root.")
    parser.add_argument("--json", action="store_true", help="Emit JSON.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    all_hits: list[dict[str, object]] = []
    missing: list[str] = []

    for relative in PUBLIC_FILES:
        candidates = [relative]
        if relative.startswith("core/"):
            candidates.insert(0, relative.replace("core/", "cevita_core/", 1))
        path = next((root / candidate for candidate in candidates if (root / candidate).exists()), None)
        if path is None:
            missing.append(" or ".join(candidates))
            continue
        all_hits.extend(scan_file(path))

    optional_checked = 0
    for relative in OPTIONAL_PUBLIC_FILES:
        path = root / relative
        if not path.exists():
            continue
        optional_checked += 1
        all_hits.extend(scan_file(path))

    result = {
        "ok": not all_hits and not missing,
        "checked_files": len(PUBLIC_FILES) + optional_checked - len(missing),
        "missing_files": missing,
        "hits": all_hits,
        "rule": "Public materials must use Cevita as the only English product name and 能力进化体 as the Chinese product name.",
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if result["ok"]:
            print("Cevita public naming check passed.")
        else:
            print("Cevita public naming check failed.")
            for hit in all_hits:
                print(f"{hit['file']}:{hit['line']}: {hit['text']}")
            for item in missing:
                print(f"missing: {item}")

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / "runtime"
FEEDBACK_DIR = RUNTIME / "tester_feedback"
PACKAGE_VERSION = "0.5.0"
PRODUCT = "Cevita / 能力进化体"
SYSTEM = "Cevita Neuron Evolution System / 能力进化体神经元养成系统"

BANNED_MARKERS = [
    "w" + "uji",
    "W" + "uji",
    "\u65e0\u6781",
    "\u8bed\u97f3",
    "\u9ea6\u514b\u98ce",
    "\u5524\u9192",
    "v" + "osk",
    "sound" + "device",
    "vo" + "ice",
    "wa" + "ke",
    "micro" + "phone",
]

TEXT_SUFFIXES = {".py", ".json", ".md", ".txt", ".bat", ".ps1", ".jsonl", ".html", ".svg", ".css", ".js"}
EXCLUDED_PARTS = {"runtime", "release", "__pycache__"}


@dataclass
class Step:
    name: str
    ok: bool
    detail: str = ""


def timestamp() -> str:
    return time.strftime("%Y%m%d_%H%M%S")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def run(cmd: list[str], timeout: int = 180) -> Step:
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT), text=True, capture_output=True, timeout=timeout)
    except Exception as exc:
        return Step(" ".join(cmd), False, str(exc))
    output = (proc.stdout + proc.stderr).strip()
    return Step(" ".join(cmd), proc.returncode == 0, output[-6000:])


def text_file(path: Path) -> bool:
    return path.suffix.lower() in TEXT_SUFFIXES


def scan_withdrawn_content() -> Step:
    hits: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in EXCLUDED_PARTS for part in path.parts):
            continue
        rel = path.relative_to(ROOT).as_posix()
        if any(marker.lower() in rel.lower() for marker in BANNED_MARKERS):
            hits.append(rel)
            continue
        if not text_file(path):
            continue
        body = path.read_text(encoding="utf-8", errors="ignore")
        if any(marker.lower() in body.lower() for marker in BANNED_MARKERS):
            hits.append(rel)
    return Step("withdrawn experiment marker scan", not hits, ", ".join(hits[:30]))


def inspect_assets() -> list[Step]:
    steps: list[Step] = []
    asset_manifest = ROOT / "assets" / "asset_manifest.json"
    snapshot_manifest = ROOT / "assets" / "snapshots" / "cevita_runtime_snapshot_manifest.json"
    source_manifest = ROOT / "assets" / "source_snapshot" / "source_snapshot_manifest.json"
    card_dir = ROOT / "assets" / "visuals" / "neuron_cards"
    main_png = ROOT / "assets" / "visuals" / "cevita_wisdom_tree_10_neurons.png"
    official_js = ROOT / "assets" / "official_site" / "index-DVMZyzGJ.js"
    official_css = ROOT / "assets" / "official_site" / "index-CWFhYXBq.css"
    official_demo = ROOT / "assets" / "official_site" / "data" / "public_demo_tree.json"
    official_ref = ROOT / "assets" / "official_site" / "data" / "cevita_reference_tree.png"
    steps.append(Step("asset manifest exists", asset_manifest.exists(), str(asset_manifest)))
    steps.append(Step("snapshot manifest exists", snapshot_manifest.exists(), str(snapshot_manifest)))
    steps.append(Step("source snapshot manifest exists", source_manifest.exists(), str(source_manifest)))
    cards = list(card_dir.glob("*.jpg")) if card_dir.exists() else []
    steps.append(Step("ten neuron cards exist", len(cards) == 10, f"count={len(cards)}"))
    steps.append(Step("main neuron image exists", main_png.exists() and main_png.stat().st_size > 500_000, f"bytes={main_png.stat().st_size if main_png.exists() else 0}"))
    steps.append(Step("official website JS bundle exists", official_js.exists() and official_js.stat().st_size > 500_000, f"bytes={official_js.stat().st_size if official_js.exists() else 0}"))
    steps.append(Step("official website CSS bundle exists", official_css.exists() and official_css.stat().st_size > 7_000, f"bytes={official_css.stat().st_size if official_css.exists() else 0}"))
    steps.append(Step("official website local data exists", official_demo.exists() and official_demo.stat().st_size > 5_000 and official_ref.exists() and official_ref.stat().st_size > 1_000_000, ""))
    if asset_manifest.exists():
        try:
            data = json.loads(asset_manifest.read_text(encoding="utf-8"))
            steps.append(Step("asset manifest version", data.get("package_version") == PACKAGE_VERSION, str(data.get("package_version"))))
            steps.append(Step("asset manifest has source snapshot", int(data.get("source_snapshot_count", 0)) >= 40, str(data.get("source_snapshot_count"))))
            steps.append(Step("asset manifest has ten cards", int(data.get("neuron_card_count", 0)) == 10, str(data.get("neuron_card_count"))))
        except Exception as exc:
            steps.append(Step("asset manifest parses", False, str(exc)))
    return steps


def inspect_graph() -> Step:
    graph = ROOT / "runtime" / "exports" / "cevita_wisdom_tree_graph.json"
    if not graph.exists():
        return Step("graph inspection", False, "graph missing")
    try:
        data = json.loads(graph.read_text(encoding="utf-8"))
    except Exception as exc:
        return Step("graph inspection", False, str(exc))
    data_source = data.get("data_source", {})
    ok = (
        len(data.get("nodes", [])) == 10
        and data.get("summary", {}).get("learning_debt") == 0
        and data_source.get("local_only") is True
        and data_source.get("network_upload") is False
        and "does not scan private computer data" in str(data_source.get("scope", ""))
    )
    detail = {
        "summary": data.get("summary", {}),
        "data_source": data_source,
    }
    return Step("graph has ten debt-free neurons and local data boundary", ok, json.dumps(detail, ensure_ascii=False))


def inspect_effect_page() -> Step:
    html = ROOT / "runtime" / "exports" / "cevita_wisdom_tree.html"
    if not html.exists():
        return Step("dynamic effect page inspection", False, "html missing")
    body = html.read_text(encoding="utf-8", errors="ignore")
    markers = [
        "查看效果",
        "cevita-canvas",
        "trunk-caption-mask",
        "index-DVMZyzGJ.js",
        "index-CWFhYXBq.css",
        "cevita-official-css",
        "cevita-official-js",
        "cevita-mobile-safe-top",
        "cevita-effect-hidden",
        "effectButtonHitbox",
        "__CEVITA_PUBLIC_DEMO_TREE__",
        "本地数据来源",
    ]
    missing = [marker for marker in markers if marker not in body]
    if "effect-canvas" in body:
        missing.append("legacy effect-canvas must not be present")
    if "crossorigin" in body:
        missing.append("browser-blocking crossorigin must not be present")
    if 'type="module"' in body:
        missing.append("browser-blocking module script must not be present")
    return Step("dynamic effect page has rotating viewer and effect button", not missing, ", ".join(missing))


def package_hint() -> dict[str, Any]:
    release = ROOT / "release"
    if not release.exists():
        return {"present": False}
    packages = sorted(release.glob("Cevita_Wisdom_Tree_10Neurons_v*.zip"), key=lambda item: item.stat().st_mtime, reverse=True)
    if not packages:
        return {"present": False}
    package = packages[0]
    return {
        "present": True,
        "path": str(package),
        "bytes": package.stat().st_size,
        "sha256": sha256(package),
    }


def write_manual_feedback_template(path: Path) -> None:
    text = """# Cevita Tester Manual Feedback

Tester:
Computer:
Windows version:
Python version:

1. Did START_HERE.bat run?

2. Did Run_Cevita_Tester_Acceptance.bat run?

3. Any error text copied from the terminal:

4. Did runtime/exports/cevita_wisdom_tree.html open?

5. Did the 10 neuron cards display in assets/visuals/neuron_cards?

6. Other observations:
"""
    path.write_text(text, encoding="utf-8")


def write_summary(report: dict[str, Any], path: Path) -> None:
    lines = [
        "# Cevita Tester Acceptance Summary",
        "",
        f"Product: {PRODUCT}",
        f"System: {SYSTEM}",
        f"Package version: {PACKAGE_VERSION}",
        f"Checked at: {report['checked_at']}",
        f"Overall: {'PASS' if report['ok'] else 'FAIL'}",
        f"Completion percent: {report['completion_percent']}%",
        "",
        "## Steps",
    ]
    for step in report["steps"]:
        lines.append(f"- {'OK' if step['ok'] else 'FAIL'} {step['name']}")
        if step.get("detail") and not step["ok"]:
            lines.append(f"  Detail: {step['detail'][:500]}")
    lines.extend(
        [
            "",
            "## What To Send Back",
            "",
            "Send the JSON report, this Markdown summary, and any terminal screenshot if a step failed.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    FEEDBACK_DIR.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    steps: list[Step] = []
    steps.append(Step("python executable found", bool(py), py))
    steps.append(Step("python version", sys.version_info >= (3, 10), sys.version.replace("\n", " ")))
    steps.extend(inspect_assets())
    steps.append(scan_withdrawn_content())
    steps.append(run([py, str(ROOT / "self_check.py")], timeout=240))
    steps.append(run([py, str(ROOT / "cevita_wisdom_tree.py"), "evolve", "--seed", "--cycles", "3"], timeout=240))
    steps.append(run([py, str(ROOT / "cevita_wisdom_tree.py"), "export"], timeout=240))
    steps.append(inspect_graph())
    steps.append(inspect_effect_page())
    steps.append(run([py, str(ROOT / "quality_gate.py")], timeout=240))
    ok_count = sum(1 for step in steps if step.ok)
    completion = 100 if ok_count == len(steps) else int(ok_count / max(1, len(steps)) * 90)
    report = {
        "ok": all(step.ok for step in steps),
        "completion_percent": completion,
        "checked_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "product": PRODUCT,
        "system": SYSTEM,
        "package_version": PACKAGE_VERSION,
        "privacy": {
            "local_only": True,
            "network_upload": False,
            "report_path": "runtime/tester_feedback",
        },
        "environment": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "python": sys.version.replace("\n", " "),
            "cwd": str(ROOT),
            "path_python": shutil.which("python"),
            "path_py_launcher": shutil.which("py"),
        },
        "package_hint": package_hint(),
        "steps": [asdict(step) for step in steps],
    }
    stamp = timestamp()
    json_path = FEEDBACK_DIR / f"tester_acceptance_{stamp}.json"
    md_path = FEEDBACK_DIR / f"tester_acceptance_{stamp}.md"
    manual_path = FEEDBACK_DIR / "manual_feedback_template.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    write_summary(report, md_path)
    write_manual_feedback_template(manual_path)
    print(f"{'PASS' if report['ok'] else 'FAIL'} tester acceptance")
    print(f"Completion: {report['completion_percent']}%")
    print(f"JSON report: {json_path}")
    print(f"Summary: {md_path}")
    print(f"Manual feedback template: {manual_path}")
    for step in steps:
        print(f"{'OK' if step.ok else 'FAIL'} {step.name}")
        if not step.ok and step.detail:
            print(step.detail[:1200])
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

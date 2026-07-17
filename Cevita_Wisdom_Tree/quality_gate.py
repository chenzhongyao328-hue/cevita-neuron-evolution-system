from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"
PACKAGE_VERSION = "0.5.0"
PACKAGE_PREFIX = f"Cevita_Wisdom_Tree_10Neurons_v{PACKAGE_VERSION}_"
PACKAGE_ROOT = "Cevita_Wisdom_Tree"
PRODUCT_NAME = "Cevita / \u80fd\u529b\u8fdb\u5316\u4f53"
SYSTEM_NAME = "Cevita Neuron Evolution System / \u80fd\u529b\u8fdb\u5316\u4f53\u795e\u7ecf\u5143\u517b\u6210\u7cfb\u7edf"

EXCLUDED_PARTS = {"runtime", "release", "__pycache__"}
TEXT_SUFFIXES = {".py", ".json", ".md", ".txt", ".bat", ".ps1", ".jsonl", ".html", ".svg", ".css", ".js"}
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

REQUIRED_FILES = [
    "LICENSE",
    "NOTICE",
    "README.md",
    "VERSION.txt",
    "config.json",
    "cevita_wisdom_tree.py",
    "quality_gate.py",
    "self_check.py",
    "full_acceptance_test.py",
    "build_release_assets.py",
    "tester_acceptance.py",
    "Package_Cevita_Wisdom_Tree.ps1",
    "START_HERE.bat",
    "Open_Cevita_Wisdom_Tree.bat",
    "Run_Cevita_Quality_Gate.bat",
    "Run_Cevita_Full_Acceptance.bat",
    "Run_Cevita_Tester_Acceptance.bat",
    "data/seed_events.jsonl",
    "docs/10_neurons.md",
    "docs/deep_learning_loop.md",
    "docs/self_evolution_protocol.md",
    "docs/package_scope.md",
    "docs/external_test_feedback.md",
    "assets/asset_manifest.json",
    "assets/snapshots/cevita_runtime_snapshot_manifest.json",
    "assets/source_snapshot/source_snapshot_manifest.json",
    "assets/visuals/cevita_wisdom_tree_10_neurons.png",
    "assets/visuals/cevita_reference_tree.png",
    "assets/visuals/cevita_rotating_effect_tree.png",
    "assets/visuals/cevita_wisdom_tree_10_neurons.svg",
    "assets/official_site/index-DVMZyzGJ.js",
    "assets/official_site/index-CWFhYXBq.css",
    "assets/official_site/data/public_demo_tree.json",
    "assets/official_site/data/cevita_reference_tree.png",
    "assets/official_site/official_index.html",
    "assets/official_site/assets/downloads.css",
    "assets/official_site/assets/downloads.js",
    "assets/official_site/assets/cevita-icon.svg",
    "assets/official_site/downloads/releases.json",
    "assets/official_site/manifest.webmanifest",
    "assets/official_site/service-worker.js",
    "assets/visuals/neuron_cards/neuron_01_memory_continuity.jpg",
]

PY_FILES = [
    "cevita_wisdom_tree.py",
    "quality_gate.py",
    "self_check.py",
    "full_acceptance_test.py",
    "build_release_assets.py",
    "tester_acceptance.py",
]


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def min_package_bytes() -> int:
    return int(load_config().get("min_release_package_bytes", 1_500_000))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def run(cmd: list[str], timeout: int = 60, cwd: Path = ROOT) -> tuple[bool, str]:
    proc = subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=True, timeout=timeout)
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def check_required_files() -> Check:
    missing = [name for name in REQUIRED_FILES if not (ROOT / name).exists()]
    return Check("required file list", not missing, ", ".join(missing))


def check_config() -> Check:
    try:
        cfg = load_config()
    except Exception as exc:
        return Check("config parses", False, str(exc))
    ok = (
        cfg.get("product") == PRODUCT_NAME
        and cfg.get("system_name") == SYSTEM_NAME
        and cfg.get("package_version") == PACKAGE_VERSION
        and cfg.get("package_kind") == "wisdom_tree_10_neurons"
        and cfg.get("neuron_count") == 10
        and cfg.get("privacy", {}).get("local_only") is True
        and cfg.get("privacy", {}).get("network_upload") is False
        and int(cfg.get("min_release_package_bytes", 0)) >= 11_000_000
        and cfg.get("quality_gate", {}).get("require_external_tester_feedback") is True
        and "does not scan private computer data" in cfg.get("privacy", {}).get("truth_boundary", "")
    )
    return Check("config identity, privacy, tester loop and size floor", ok, json.dumps(cfg, ensure_ascii=False))


def text_file(path: Path) -> bool:
    return path.suffix.lower() in TEXT_SUFFIXES


def check_no_banned_content() -> Check:
    leaks: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in EXCLUDED_PARTS for part in path.parts):
            continue
        rel = path.relative_to(ROOT).as_posix()
        if any(marker.lower() in rel.lower() for marker in BANNED_MARKERS):
            leaks.append(rel)
            continue
        if not text_file(path):
            continue
        try:
            body = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if any(marker.lower() in body.lower() for marker in BANNED_MARKERS):
            leaks.append(rel)
    return Check("package has no withdrawn-route content", not leaks, ", ".join(leaks))


def check_no_bom() -> Check:
    failures: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in EXCLUDED_PARTS for part in path.parts):
            continue
        if not text_file(path):
            continue
        if path.read_bytes().startswith(b"\xef\xbb\xbf"):
            failures.append(str(path.relative_to(ROOT)))
    return Check("text files have no UTF-8 BOM", not failures, ", ".join(failures))


def check_python_compile() -> Check:
    failures: list[str] = []
    syntax = "import pathlib, sys; compile(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8-sig'), sys.argv[1], 'exec')"
    for name in PY_FILES:
        ok, out = run([sys.executable, "-B", "-c", syntax, str(ROOT / name)], timeout=30)
        if not ok:
            failures.append(f"{name}: {out}")
    return Check("python files compile", not failures, "\n".join(failures))


def check_release_assets() -> Check:
    failures: list[str] = []
    manifest_path = ROOT / "assets" / "asset_manifest.json"
    snapshot_manifest_path = ROOT / "assets" / "snapshots" / "cevita_runtime_snapshot_manifest.json"
    png_path = ROOT / "assets" / "visuals" / "cevita_wisdom_tree_10_neurons.png"
    reference_tree_path = ROOT / "assets" / "visuals" / "cevita_reference_tree.png"
    effect_tree_path = ROOT / "assets" / "visuals" / "cevita_rotating_effect_tree.png"
    svg_path = ROOT / "assets" / "visuals" / "cevita_wisdom_tree_10_neurons.svg"
    official_js_path = ROOT / "assets" / "official_site" / "index-DVMZyzGJ.js"
    official_css_path = ROOT / "assets" / "official_site" / "index-CWFhYXBq.css"
    official_demo_path = ROOT / "assets" / "official_site" / "data" / "public_demo_tree.json"
    official_ref_path = ROOT / "assets" / "official_site" / "data" / "cevita_reference_tree.png"
    official_index_path = ROOT / "assets" / "official_site" / "official_index.html"
    download_css_path = ROOT / "assets" / "official_site" / "assets" / "downloads.css"
    download_js_path = ROOT / "assets" / "official_site" / "assets" / "downloads.js"
    release_manifest_path = ROOT / "assets" / "official_site" / "downloads" / "releases.json"
    source_manifest_path = ROOT / "assets" / "source_snapshot" / "source_snapshot_manifest.json"
    cards_dir = ROOT / "assets" / "visuals" / "neuron_cards"

    if not manifest_path.exists():
        failures.append("asset manifest missing")
    if not snapshot_manifest_path.exists():
        failures.append("snapshot manifest missing")
    if not svg_path.exists():
        failures.append("neuron SVG missing")
    if not png_path.exists() or png_path.stat().st_size < 500_000:
        failures.append(f"neuron PNG too small or missing: {png_path.stat().st_size if png_path.exists() else 0}")
    if not reference_tree_path.exists() or reference_tree_path.stat().st_size < 1_000_000:
        failures.append(f"official reference tree PNG too small or missing: {reference_tree_path.stat().st_size if reference_tree_path.exists() else 0}")
    if not effect_tree_path.exists() or effect_tree_path.stat().st_size < 1_000_000:
        failures.append(f"rotating effect tree PNG too small or missing: {effect_tree_path.stat().st_size if effect_tree_path.exists() else 0}")
    if not official_js_path.exists() or official_js_path.stat().st_size < 500_000:
        failures.append(f"official website JS bundle too small or missing: {official_js_path.stat().st_size if official_js_path.exists() else 0}")
    if not official_css_path.exists() or official_css_path.stat().st_size < 7_000:
        failures.append(f"official website CSS bundle too small or missing: {official_css_path.stat().st_size if official_css_path.exists() else 0}")
    if not official_demo_path.exists() or official_demo_path.stat().st_size < 5_000:
        failures.append(f"official website demo data too small or missing: {official_demo_path.stat().st_size if official_demo_path.exists() else 0}")
    if not official_ref_path.exists() or official_ref_path.stat().st_size < 1_000_000:
        failures.append(f"official website reference tree too small or missing: {official_ref_path.stat().st_size if official_ref_path.exists() else 0}")
    if not download_css_path.exists() or download_css_path.stat().st_size < 5_000:
        failures.append("official website download-center CSS missing or too small")
    if not download_js_path.exists() or download_js_path.stat().st_size < 3_000:
        failures.append("official website download-center JS missing or too small")
    if official_index_path.exists():
        official_index = official_index_path.read_text(encoding="utf-8-sig", errors="replace")
        for marker in ("download-center-trigger", "点此下载 Windows 包", "HarmonyOS · Android · iOS"):
            if marker not in official_index:
                failures.append(f"official website download marker missing: {marker}")
    else:
        failures.append("official website index missing")
    if release_manifest_path.exists():
        try:
            release_manifest = json.loads(release_manifest_path.read_text(encoding="utf-8-sig"))
            artifacts = release_manifest.get("artifacts", {})
            if not {"windows", "macos_linux", "web_pwa"}.issubset(artifacts):
                failures.append("release manifest platform artifacts incomplete")
            if artifacts.get("web_pwa", {}).get("native_package") is not False:
                failures.append("release manifest must not claim a native HarmonyOS/mobile package")
        except Exception as exc:
            failures.append(f"release manifest parse failed: {exc}")
    else:
        failures.append("release manifest missing")
    if not source_manifest_path.exists():
        failures.append("source snapshot manifest missing")

    summaries = list((ROOT / "assets" / "snapshots").glob("*_summary.json")) if (ROOT / "assets" / "snapshots").exists() else []
    if len(summaries) < 5:
        failures.append(f"not enough sanitized snapshots: {len(summaries)}")

    cards = list(cards_dir.glob("*.jpg")) if cards_dir.exists() else []
    card_bytes = sum(path.stat().st_size for path in cards)
    if len(cards) != 10:
        failures.append(f"neuron card count must be 10: {len(cards)}")
    if card_bytes < 5_000_000:
        failures.append(f"neuron cards too small: {card_bytes}")

    if source_manifest_path.exists():
        try:
            source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
            if int(source_manifest.get("copied_count", 0)) < 40:
                failures.append("source snapshot copied_count too low")
        except Exception as exc:
            failures.append(f"source snapshot manifest parse failed: {exc}")

    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest.get("package_version") != PACKAGE_VERSION:
                failures.append("asset manifest version mismatch")
            if int(manifest.get("snapshot_count", 0)) < 5:
                failures.append("asset manifest snapshot_count too low")
            if int(manifest.get("source_snapshot_count", 0)) < 40:
                failures.append("asset manifest source_snapshot_count too low")
            if int(manifest.get("visual_count", 0)) < 2:
                failures.append("asset manifest visual_count too low")
            if int(manifest.get("neuron_card_count", 0)) != 10:
                failures.append("asset manifest neuron_card_count not 10")
        except Exception as exc:
            failures.append(f"asset manifest parse failed: {exc}")

    return Check("release assets and sanitized snapshots", not failures, "; ".join(failures))


def check_tester_feedback_contract() -> Check:
    failures: list[str] = []
    script = ROOT / "tester_acceptance.py"
    launcher = ROOT / "Run_Cevita_Tester_Acceptance.bat"
    doc = ROOT / "docs" / "external_test_feedback.md"
    if not script.exists():
        failures.append("tester_acceptance.py missing")
    if not launcher.exists():
        failures.append("tester launcher missing")
    if not doc.exists():
        failures.append("external feedback doc missing")
    if script.exists():
        body = script.read_text(encoding="utf-8", errors="ignore")
        expected = ["runtime", "tester_feedback", "manual_feedback_template.md", PACKAGE_VERSION]
        missing = [item for item in expected if item not in body]
        if missing:
            failures.append("tester_acceptance.py contract missing: " + ", ".join(missing))
    return Check("external tester feedback contract", not failures, "; ".join(failures))


def check_wisdom_tree() -> Check:
    failures: list[str] = []
    ok, out = run([sys.executable, str(ROOT / "cevita_wisdom_tree.py"), "evolve", "--seed", "--cycles", "2"], timeout=60)
    if not ok or '"ok": true' not in out:
        failures.append("evolve failed: " + out)

    ok, out = run([sys.executable, str(ROOT / "cevita_wisdom_tree.py"), "export"], timeout=60)
    if not ok or "cevita_wisdom_tree_graph.json" not in out:
        failures.append("export failed: " + out)

    graph_path = ROOT / "runtime" / "exports" / "cevita_wisdom_tree_graph.json"
    if not graph_path.exists():
        failures.append("graph missing")
    else:
        graph = json.loads(graph_path.read_text(encoding="utf-8"))
        if len(graph.get("nodes", [])) != 10:
            failures.append(f"node count={len(graph.get('nodes', []))}")
        if graph.get("summary", {}).get("learning_debt", 1) != 0:
            failures.append("learning debt not cleared")
        data_source = graph.get("data_source", {})
        if data_source.get("local_only") is not True or data_source.get("network_upload") is not False:
            failures.append("graph local data source flags missing")
        if "does not scan private computer data" not in str(data_source.get("scope", "")):
            failures.append("graph local data boundary text missing")
    html_path = ROOT / "runtime" / "exports" / "cevita_wisdom_tree.html"
    if not html_path.exists():
        failures.append("html missing")
    else:
        html = html_path.read_text(encoding="utf-8", errors="ignore")
        if "本地数据来源" not in html or "不自动扫描私人文件" not in html:
            failures.append("html local data boundary text missing")
        for marker in [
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
        ]:
            if marker not in html:
                failures.append(f"dynamic effect marker missing: {marker}")
        if "effect-canvas" in html:
            failures.append("html still contains legacy generated effect-canvas")
        if "crossorigin" in html:
            failures.append("html still contains browser-blocking crossorigin marker for local file mode")
        if 'type="module"' in html:
            failures.append("html still uses module script, which can fail in local file mode")

    return Check("wisdom tree evolves and exports", not failures, "; ".join(failures))


def check_source_tree_clean(source_tree: bool) -> Check:
    if not source_tree:
        return Check("source tree generated artifacts", True, "skipped")
    found: list[str] = []
    for name in ["__pycache__", ".venv"]:
        if (ROOT / name).exists():
            found.append(name)
    return Check("source tree has no forbidden generated artifacts", not found, ", ".join(found))


def check_release_archive_policy() -> Check:
    release_dir = ROOT / "release"
    if not release_dir.exists():
        return Check("release keeps only latest zip package", True, "no release directory")
    packages = sorted(release_dir.glob("Cevita_Wisdom_Tree_10Neurons_v*.zip"))
    ok = len(packages) <= 1
    detail = ", ".join(path.name for path in packages)
    return Check("release keeps only latest zip package", ok, detail)


def latest_package() -> Path | None:
    if not (ROOT / "release").exists():
        return None
    packages = sorted((ROOT / "release").glob(f"{PACKAGE_PREFIX}*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    return packages[0] if packages else None


def package_text_name(name: str) -> bool:
    return Path(name).suffix.lower() in TEXT_SUFFIXES


def check_package(require_package: bool) -> Check:
    package = latest_package()
    if package is None:
        return Check("release package content", not require_package, "no release package found")

    failures: list[str] = []
    if package.stat().st_size < min_package_bytes():
        failures.append(f"package too small: {package.stat().st_size} < {min_package_bytes()}")

    with zipfile.ZipFile(package) as zf:
        names = [info.filename.replace("\\", "/") for info in zf.infolist()]
        roots = {name.split("/", 1)[0] for name in names if name}
        if roots != {PACKAGE_ROOT}:
            failures.append(f"bad roots={sorted(roots)}")

        required = {f"{PACKAGE_ROOT}/{name}" for name in REQUIRED_FILES}
        missing = sorted(required - set(names))
        if missing:
            failures.append("missing: " + ", ".join(missing))

        if f"{PACKAGE_ROOT}/PACKAGE_MANIFEST.txt" not in names:
            failures.append("PACKAGE_MANIFEST.txt missing")
        required_runtime_exports = {
            f"{PACKAGE_ROOT}/runtime/exports/cevita_wisdom_tree.html",
            f"{PACKAGE_ROOT}/runtime/exports/cevita_wisdom_tree_graph.json",
        }
        missing_runtime_exports = sorted(required_runtime_exports - set(names))
        if missing_runtime_exports:
            failures.append("missing runtime preview export: " + ", ".join(missing_runtime_exports))
        for name in names:
            runtime_preview_allowed = (
                name in required_runtime_exports
                or name == f"{PACKAGE_ROOT}/runtime/wisdom_tree_state.json"
            )
            if "__pycache__" in name or "/release/" in name:
                failures.append("generated artifact included")
                break
            if "/runtime/" in name and not runtime_preview_allowed:
                failures.append(f"forbidden runtime artifact included: {name}")
                break
        for name in names:
            if any(marker.lower() in name.lower() for marker in BANNED_MARKERS):
                failures.append("withdrawn-route path marker included")
                break
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            if not package_text_name(name):
                continue
            body = zf.read(info.filename).decode("utf-8", errors="ignore")
            if any(marker.lower() in body.lower() for marker in BANNED_MARKERS):
                failures.append(f"withdrawn-route text marker included: {name}")
                break

    detail = f"{package.name}; bytes={package.stat().st_size}; sha256={sha256(package)}"
    if failures:
        detail += "; " + "; ".join(failures)
    return Check("release package content", not failures, detail)


def check_package_extract(require_package: bool) -> Check:
    package = latest_package()
    if package is None:
        return Check("release package extracts and self-checks", not require_package, "no release package found")

    temp_dir = Path(tempfile.mkdtemp(prefix="cevita_wisdom_tree_verify_"))
    try:
        with zipfile.ZipFile(package) as zf:
            zf.extractall(temp_dir)
        roots = [path for path in temp_dir.iterdir() if path.is_dir()]
        if len(roots) != 1:
            return Check("release package extracts and self-checks", False, f"roots={roots}")
        ok, out = run([sys.executable, str(roots[0] / "self_check.py")], cwd=roots[0], timeout=180)
        return Check("release package extracts and self-checks", ok, out)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Cevita wisdom tree quality gate.")
    parser.add_argument("--source-tree", action="store_true")
    parser.add_argument("--require-package", action="store_true")
    args = parser.parse_args()

    checks = [
        check_required_files(),
        check_config(),
        check_no_banned_content(),
        check_no_bom(),
        check_python_compile(),
        check_release_assets(),
        check_tester_feedback_contract(),
        check_wisdom_tree(),
        check_source_tree_clean(args.source_tree or args.require_package),
        check_release_archive_policy(),
        check_package(args.require_package),
        check_package_extract(args.require_package),
    ]

    failed: list[str] = []
    for check in checks:
        print(f"{'OK' if check.ok else 'FAIL'} {check.name}")
        if check.detail and not check.ok:
            print(check.detail)
        if not check.ok:
            failed.append(check.name)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

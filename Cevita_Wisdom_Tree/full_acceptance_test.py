from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import time
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parent
RELEASE = ROOT / "release"
PACKAGE_VERSION = "0.5.0"
PACKAGE_PREFIX = f"Cevita_Wisdom_Tree_10Neurons_v{PACKAGE_VERSION}_"
VERIFY_DIR = RELEASE / "_acceptance_verify"


@dataclass
class Step:
    name: str
    ok: bool
    detail: str = ""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def run(cmd: list[str], cwd: Path, timeout: int = 120) -> Step:
    try:
        proc = subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=True, timeout=timeout)
    except Exception as exc:
        return Step(" ".join(cmd), False, str(exc))
    return Step(" ".join(cmd), proc.returncode == 0, (proc.stdout + proc.stderr).strip()[-4000:])


def latest_package() -> Path | None:
    if not RELEASE.exists():
        return None
    packages = sorted(RELEASE.glob(f"{PACKAGE_PREFIX}*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    return packages[0] if packages else None


def clean_verify_dir() -> None:
    RELEASE.mkdir(exist_ok=True)
    resolved_release = RELEASE.resolve()
    resolved_verify = VERIFY_DIR.resolve()
    if not str(resolved_verify).lower().startswith(str(resolved_release).lower()):
        raise RuntimeError(f"Unsafe verify path: {resolved_verify}")
    if VERIFY_DIR.exists():
        shutil.rmtree(VERIFY_DIR)
    VERIFY_DIR.mkdir(parents=True)


def write_report(package: Path | None, steps: list[Step]) -> Path:
    package_info = None
    if package:
        package_info = {
            "path": str(package),
            "bytes": package.stat().st_size,
            "megabytes": round(package.stat().st_size / 1024 / 1024, 3),
            "sha256": sha256(package),
        }
    report = {
        "ok": all(step.ok for step in steps),
        "completion_percent": 100 if all(step.ok for step in steps) else int(sum(1 for step in steps if step.ok) / max(1, len(steps)) * 90),
        "checked_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "package_version": PACKAGE_VERSION,
        "package": package_info,
        "steps": [asdict(step) for step in steps],
    }
    report_dir = RELEASE if package or RELEASE.exists() else ROOT / "runtime" / "acceptance_reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    out = report_dir / f"acceptance_report_{time.strftime('%Y%m%d_%H%M%S')}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def graph_boundary_step(root: Path) -> Step:
    graph = root / "runtime" / "exports" / "cevita_wisdom_tree_graph.json"
    if not graph.exists():
        return Step("graph has ten debt-free neurons and local data boundary", False, "graph missing")
    data = json.loads(graph.read_text(encoding="utf-8"))
    data_source = data.get("data_source", {})
    ok = (
        len(data.get("nodes", [])) == 10
        and data.get("summary", {}).get("learning_debt") == 0
        and data_source.get("local_only") is True
        and data_source.get("network_upload") is False
        and "does not scan private computer data" in str(data_source.get("scope", ""))
    )
    detail = {"summary": data.get("summary", {}), "data_source": data_source}
    return Step("graph has ten debt-free neurons and local data boundary", ok, json.dumps(detail, ensure_ascii=False))


def installed_package_mode() -> bool:
    return (
        (ROOT / "PACKAGE_MANIFEST.txt").exists()
        and (ROOT / "assets").exists()
        and (ROOT / "docs").exists()
        and not latest_package()
    )


def run_installed_acceptance() -> list[Step]:
    steps = [Step("installed package mode", True, "no nested release zip; verifying extracted package root")]
    steps.append(run([sys.executable, str(ROOT / "self_check.py")], ROOT, timeout=180))
    steps.append(run([sys.executable, str(ROOT / "tester_acceptance.py")], ROOT, timeout=240))
    steps.append(run([sys.executable, str(ROOT / "cevita_wisdom_tree.py"), "evolve", "--seed", "--cycles", "3"], ROOT, timeout=180))
    steps.append(run([sys.executable, str(ROOT / "cevita_wisdom_tree.py"), "export"], ROOT, timeout=180))
    steps.append(graph_boundary_step(ROOT))
    steps.append(run([sys.executable, str(ROOT / "quality_gate.py")], ROOT, timeout=180))
    return steps


def inspect_package(package: Path) -> list[Step]:
    steps: list[Step] = []
    min_bytes = int(json.loads((ROOT / "config.json").read_text(encoding="utf-8")).get("min_release_package_bytes", 1_500_000))
    steps.append(Step("package size floor", package.stat().st_size >= min_bytes, f"bytes={package.stat().st_size}; min={min_bytes}"))

    with zipfile.ZipFile(package) as zf:
        names = [info.filename.replace("\\", "/") for info in zf.infolist()]
        required = [
            "Cevita_Wisdom_Tree/assets/asset_manifest.json",
            "Cevita_Wisdom_Tree/assets/snapshots/cevita_runtime_snapshot_manifest.json",
            "Cevita_Wisdom_Tree/assets/source_snapshot/source_snapshot_manifest.json",
            "Cevita_Wisdom_Tree/assets/visuals/cevita_wisdom_tree_10_neurons.png",
            "Cevita_Wisdom_Tree/assets/visuals/cevita_reference_tree.png",
            "Cevita_Wisdom_Tree/assets/visuals/cevita_rotating_effect_tree.png",
            "Cevita_Wisdom_Tree/assets/visuals/cevita_wisdom_tree_10_neurons.svg",
            "Cevita_Wisdom_Tree/assets/official_site/index-DVMZyzGJ.js",
            "Cevita_Wisdom_Tree/assets/official_site/index-CWFhYXBq.css",
            "Cevita_Wisdom_Tree/assets/official_site/data/public_demo_tree.json",
            "Cevita_Wisdom_Tree/assets/official_site/data/cevita_reference_tree.png",
            "Cevita_Wisdom_Tree/assets/official_site/official_index.html",
            "Cevita_Wisdom_Tree/assets/visuals/neuron_cards/neuron_01_memory_continuity.jpg",
            "Cevita_Wisdom_Tree/docs/deep_learning_loop.md",
            "Cevita_Wisdom_Tree/docs/self_evolution_protocol.md",
            "Cevita_Wisdom_Tree/docs/package_scope.md",
            "Cevita_Wisdom_Tree/docs/external_test_feedback.md",
            "Cevita_Wisdom_Tree/tester_acceptance.py",
            "Cevita_Wisdom_Tree/Run_Cevita_Tester_Acceptance.bat",
            "Cevita_Wisdom_Tree/Open_Cevita_Wisdom_Tree.bat",
        ]
        missing = [name for name in required if name not in names]
        steps.append(Step("package includes assets, docs and tester loop", not missing, ", ".join(missing)))

        snapshot_summaries = [name for name in names if name.startswith("Cevita_Wisdom_Tree/assets/snapshots/") and name.endswith("_summary.json")]
        steps.append(Step("package includes sanitized snapshot summaries", len(snapshot_summaries) >= 5, f"count={len(snapshot_summaries)}"))

        source_files = [name for name in names if name.startswith("Cevita_Wisdom_Tree/assets/source_snapshot/") and not name.endswith("/")]
        steps.append(Step("package includes Cevita source snapshot", len(source_files) >= 40, f"count={len(source_files)}"))

        card_infos = [
            info
            for info in zf.infolist()
            if info.filename.replace("\\", "/").startswith("Cevita_Wisdom_Tree/assets/visuals/neuron_cards/")
            and info.filename.lower().endswith(".jpg")
        ]
        card_bytes = sum(info.file_size for info in card_infos)
        steps.append(Step("package includes ten neuron cards", len(card_infos) == 10, f"count={len(card_infos)}"))
        steps.append(Step("package includes substantial neuron cards", card_bytes >= 5_000_000, f"bytes={card_bytes}"))

        png_info = next(
            (info for info in zf.infolist() if info.filename.replace("\\", "/") == "Cevita_Wisdom_Tree/assets/visuals/cevita_wisdom_tree_10_neurons.png"),
            None,
        )
        steps.append(Step("package includes substantial neuron PNG", bool(png_info and png_info.file_size >= 500_000), f"bytes={png_info.file_size if png_info else 0}"))
        effect_tree_info = next(
            (info for info in zf.infolist() if info.filename.replace("\\", "/") == "Cevita_Wisdom_Tree/assets/visuals/cevita_rotating_effect_tree.png"),
            None,
        )
        reference_tree_info = next(
            (info for info in zf.infolist() if info.filename.replace("\\", "/") == "Cevita_Wisdom_Tree/assets/visuals/cevita_reference_tree.png"),
            None,
        )
        steps.append(Step("package includes official reference tree PNG", bool(reference_tree_info and reference_tree_info.file_size >= 1_000_000), f"bytes={reference_tree_info.file_size if reference_tree_info else 0}"))
        steps.append(Step("package includes rotating effect tree PNG", bool(effect_tree_info and effect_tree_info.file_size >= 1_000_000), f"bytes={effect_tree_info.file_size if effect_tree_info else 0}"))
        official_js_info = next(
            (info for info in zf.infolist() if info.filename.replace("\\", "/") == "Cevita_Wisdom_Tree/assets/official_site/index-DVMZyzGJ.js"),
            None,
        )
        official_css_info = next(
            (info for info in zf.infolist() if info.filename.replace("\\", "/") == "Cevita_Wisdom_Tree/assets/official_site/index-CWFhYXBq.css"),
            None,
        )
        official_demo_info = next(
            (info for info in zf.infolist() if info.filename.replace("\\", "/") == "Cevita_Wisdom_Tree/assets/official_site/data/public_demo_tree.json"),
            None,
        )
        official_site_ref_info = next(
            (info for info in zf.infolist() if info.filename.replace("\\", "/") == "Cevita_Wisdom_Tree/assets/official_site/data/cevita_reference_tree.png"),
            None,
        )
        steps.append(Step("package includes official website JS bundle", bool(official_js_info and official_js_info.file_size >= 500_000), f"bytes={official_js_info.file_size if official_js_info else 0}"))
        steps.append(Step("package includes official website CSS bundle", bool(official_css_info and official_css_info.file_size >= 7_000), f"bytes={official_css_info.file_size if official_css_info else 0}"))
        steps.append(Step("package includes official website local data", bool(official_demo_info and official_demo_info.file_size >= 5_000 and official_site_ref_info and official_site_ref_info.file_size >= 1_000_000), f"json={official_demo_info.file_size if official_demo_info else 0}; png={official_site_ref_info.file_size if official_site_ref_info else 0}"))

    return steps


def main() -> int:
    steps: list[Step] = []
    package = latest_package()
    if package is None:
        if installed_package_mode():
            steps.extend(run_installed_acceptance())
            report = write_report(None, steps)
            for step in steps:
                print(f"{'OK' if step.ok else 'FAIL'} {step.name}")
                if step.detail and not step.ok:
                    print(step.detail)
            print(f"Acceptance report: {report}")
            return 0 if all(step.ok for step in steps) else 1

        steps.append(Step("find package", False, f"No {PACKAGE_PREFIX}*.zip found."))
        report = write_report(None, steps)
        print(f"FAIL acceptance report: {report}")
        return 1

    steps.append(Step("find package", True, str(package)))
    steps.extend(inspect_package(package))
    steps.append(run([sys.executable, str(ROOT / "quality_gate.py"), "--source-tree", "--require-package"], ROOT, timeout=240))

    clean_verify_dir()
    with zipfile.ZipFile(package) as zf:
        zf.extractall(VERIFY_DIR)

    roots = [path for path in VERIFY_DIR.iterdir() if path.is_dir()]
    if len(roots) != 1:
        steps.append(Step("extract package", False, str(roots)))
    else:
        extracted = roots[0]
        steps.append(Step("extract package", True, str(extracted)))
        steps.append(run([sys.executable, str(extracted / "self_check.py")], extracted, timeout=180))
        steps.append(run([sys.executable, str(extracted / "tester_acceptance.py")], extracted, timeout=240))
        steps.append(run([sys.executable, str(extracted / "cevita_wisdom_tree.py"), "evolve", "--seed", "--cycles", "3"], extracted, timeout=180))
        steps.append(run([sys.executable, str(extracted / "cevita_wisdom_tree.py"), "export"], extracted, timeout=180))

        steps.append(graph_boundary_step(extracted))

        steps.append(run([sys.executable, str(extracted / "quality_gate.py")], extracted, timeout=180))

    report = write_report(package, steps)
    for step in steps:
        print(f"{'OK' if step.ok else 'FAIL'} {step.name}")
        if step.detail and not step.ok:
            print(step.detail)
    print(f"Acceptance report: {report}")

    try:
        clean_verify_dir()
        VERIFY_DIR.rmdir()
    except Exception as exc:
        print(f"WARN cleanup failed: {exc}")

    return 0 if all(step.ok for step in steps) else 1


if __name__ == "__main__":
    raise SystemExit(main())

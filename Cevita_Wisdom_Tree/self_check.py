from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PACKAGE_VERSION = "0.5.0"
PRODUCT_NAME = "Cevita / \u80fd\u529b\u8fdb\u5316\u4f53"
TEN_NEURON_TITLE = "10 \u4e2a\u6838\u5fc3\u795e\u7ecf\u5143"

PY_FILES = [
    "cevita_wisdom_tree.py",
    "quality_gate.py",
    "self_check.py",
    "full_acceptance_test.py",
    "build_release_assets.py",
    "tester_acceptance.py",
]


def run(cmd: list[str], timeout: int = 30) -> tuple[bool, str]:
    proc = subprocess.run(cmd, cwd=str(ROOT), text=True, capture_output=True, timeout=timeout)
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def contains(path: Path, needle: str) -> bool:
    return needle in path.read_text(encoding="utf-8", errors="ignore")


def file_size(path: Path) -> int:
    return path.stat().st_size if path.exists() else 0


def main() -> int:
    checks: list[tuple[str, bool, str]] = []
    py = sys.executable
    syntax = "import pathlib, sys; compile(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8-sig'), sys.argv[1], 'exec')"

    for name in PY_FILES:
        checks.append((f"{name} compiles", *run([py, "-B", "-c", syntax, str(ROOT / name)])))

    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    checks.append(("config names Cevita", cfg.get("product") == PRODUCT_NAME, ""))
    checks.append(("config version is current", cfg.get("package_version") == PACKAGE_VERSION, ""))
    checks.append(("config requires ten neurons", cfg.get("neuron_count") == 10, ""))
    checks.append(("tester acceptance script exists", (ROOT / "tester_acceptance.py").exists(), ""))
    checks.append(("tester acceptance launcher exists", (ROOT / "Run_Cevita_Tester_Acceptance.bat").exists(), ""))
    checks.append(("wisdom tree web launcher exists", (ROOT / "Open_Cevita_Wisdom_Tree.bat").exists(), ""))
    checks.append(("external feedback doc exists", (ROOT / "docs" / "external_test_feedback.md").exists(), ""))

    ok, out = run([py, str(ROOT / "cevita_wisdom_tree.py"), "status"])
    checks.append(("status command runs", ok and '"ok": true' in out, out))

    ok, out = run([py, str(ROOT / "cevita_wisdom_tree.py"), "evolve", "--seed", "--cycles", "2"], timeout=60)
    checks.append(("evolution cycle runs", ok and '"ok": true' in out, out))

    ok, out = run([py, str(ROOT / "cevita_wisdom_tree.py"), "export"], timeout=60)
    checks.append(("graph export runs", ok and "cevita_wisdom_tree_graph.json" in out, out))

    graph_path = ROOT / "runtime" / "exports" / "cevita_wisdom_tree_graph.json"
    html_path = ROOT / "runtime" / "exports" / "cevita_wisdom_tree.html"
    checks.append(("runtime graph exists", graph_path.exists(), ""))
    checks.append(("runtime html exists", html_path.exists(), ""))
    if graph_path.exists():
        graph = json.loads(graph_path.read_text(encoding="utf-8"))
        data_source = graph.get("data_source", {})
        checks.append(("graph declares local data source", data_source.get("local_only") is True and data_source.get("network_upload") is False, json.dumps(data_source, ensure_ascii=False)))
    else:
        checks.append(("graph declares local data source", False, "graph missing"))
    checks.append(
        (
            "runtime html declares local data boundary",
            html_path.exists() and contains(html_path, "本地数据来源") and contains(html_path, "不自动扫描私人文件"),
            "",
        )
    )
    checks.append(
        (
            "runtime html uses official website viewer and effect button",
            html_path.exists()
            and contains(html_path, "查看效果")
            and contains(html_path, "cevita-canvas")
            and contains(html_path, "trunk-caption-mask")
            and contains(html_path, "index-DVMZyzGJ.js")
            and contains(html_path, "index-CWFhYXBq.css")
            and contains(html_path, "__CEVITA_PUBLIC_DEMO_TREE__")
            and contains(html_path, "cevita-official-css")
            and contains(html_path, "cevita-official-js")
            and not contains(html_path, "effect-canvas"),
            "",
        )
    )
    checks.append(
        (
            "runtime html avoids local file browser blockers",
            html_path.exists()
            and not contains(html_path, "crossorigin")
            and not contains(html_path, 'type="module"'),
            "",
        )
    )
    checks.append(("docs describe ten neurons", contains(ROOT / "docs" / "10_neurons.md", TEN_NEURON_TITLE), ""))
    checks.append(("deep learning doc exists", (ROOT / "docs" / "deep_learning_loop.md").exists(), ""))
    checks.append(("self evolution protocol exists", (ROOT / "docs" / "self_evolution_protocol.md").exists(), ""))
    checks.append(("package scope exists", (ROOT / "docs" / "package_scope.md").exists(), ""))
    checks.append(("asset manifest exists", (ROOT / "assets" / "asset_manifest.json").exists(), ""))
    checks.append(("snapshot manifest exists", (ROOT / "assets" / "snapshots" / "cevita_runtime_snapshot_manifest.json").exists(), ""))
    checks.append(("source snapshot manifest exists", (ROOT / "assets" / "source_snapshot" / "source_snapshot_manifest.json").exists(), ""))

    card_files = list((ROOT / "assets" / "visuals" / "neuron_cards").glob("*.jpg"))
    card_bytes = sum(path.stat().st_size for path in card_files)
    checks.append(("ten neuron cards exist", len(card_files) == 10, f"count={len(card_files)}"))
    checks.append(("neuron cards are substantial", card_bytes >= 5_000_000, f"bytes={card_bytes}"))
    checks.append(
        (
            "generated neuron PNG exists",
            file_size(ROOT / "assets" / "visuals" / "cevita_wisdom_tree_10_neurons.png") >= 500_000,
            "",
        )
    )
    checks.append(
        (
            "official reference tree PNG exists",
            file_size(ROOT / "assets" / "visuals" / "cevita_reference_tree.png") >= 1_000_000,
            "",
        )
    )
    checks.append(
        (
            "rotating effect tree PNG exists",
            file_size(ROOT / "assets" / "visuals" / "cevita_rotating_effect_tree.png") >= 1_000_000,
            "",
        )
    )
    checks.append(
        (
            "official website JS bundle exists",
            file_size(ROOT / "assets" / "official_site" / "index-DVMZyzGJ.js") >= 500_000,
            "",
        )
    )
    checks.append(
        (
            "official website CSS bundle exists",
            file_size(ROOT / "assets" / "official_site" / "index-CWFhYXBq.css") >= 7_000,
            "",
        )
    )
    checks.append(
        (
            "official website local data exists",
            file_size(ROOT / "assets" / "official_site" / "data" / "public_demo_tree.json") >= 5_000
            and file_size(ROOT / "assets" / "official_site" / "data" / "cevita_reference_tree.png") >= 1_000_000,
            "",
        )
    )
    checks.append(("generated neuron SVG exists", (ROOT / "assets" / "visuals" / "cevita_wisdom_tree_10_neurons.svg").exists(), ""))

    failed: list[str] = []
    for name, ok, detail in checks:
        print(f"{'OK' if ok else 'FAIL'} {name}")
        if detail and not ok:
            print(detail)
        if not ok:
            failed.append(name)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

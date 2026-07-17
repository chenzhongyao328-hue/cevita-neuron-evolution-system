from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Route:
    name: str
    reason: str
    skills: list[str]
    preflight_actions: list[str]
    gates: list[str]
    notes: list[str]


GENERATION_HINTS = (
    r"\u751f\u6210|\u5236\u4f5c|\u7f16\u8f91|\u7f16\u5236|\u7ed8\u5236|\u5bfc\u51fa|\u8f93\u51fa|\u5efa\u7acb|\u523b\u5236|\u6784\u7ec4|\u523f\u4f5c|\u5f55\u5236|\u7efc\u5408|\u505a|\u753b|"
    r"create|build|generate|draft|draw|render|compose|export|write|produce|model|diagram|design|video|image|report|proposal|plan|contract|agreement|ppt|word|docx|pptx|mou|"
    r"neuron|infographic|icon|logo|3d|cad|layout|note|code|script|table|chart"
)

GENERATOR_VERBS = [
    "\u751f\u6210",
    "\u5236\u4f5c",
    "\u7f16\u8f91",
    "\u7f16\u5236",
    "\u7ed8\u5236",
    "\u5bfc\u51fa",
    "\u8f93\u51fa",
    "\u5efa\u7acb",
    "\u5efa\u6a21",
    "\u7efc\u5408",
    "\u505a",
    "\u523b\u5236",
    "\u7edf\u8ba1",
    "create",
    "build",
    "generate",
    "draw",
    "render",
    "compose",
    "draft",
    "export",
    "write",
    "produce",
    "make",
    "model",
    "design",
    "prepare",
]

GENERATION_OBJECTS = [
    "\u6587\u4ef6",
    "\u6587\u6863",
    "\u6587\u5b57",
    "\u62a5\u544a",
    "\u534f\u8bae",
    "\u89c4\u5212",
    "\u63d0\u6848",
    "\u7b56\u7565",
    "\u9879\u76ee",
    "\u56fe\u7247",
    "\u89c6\u9891",
    "\u5c55\u793a",
    "\u5e16\u5b50",
    "word",
    "doc",
    "docx",
    "ppt",
    "pptx",
    "excel",
    "xlsx",
    "pdf",
    "table",
    "chart",
    "diagram",
    "neuron",
    "logo",
    "mou",
    "video",
    "image",
    "code",
    "script",
    "3d",
    "cad",
    "layout",
    "template",
    "report",
]

GENERATOR_PATTERN = re.compile(GENERATION_HINTS, re.IGNORECASE)
MANDATE_PATTERN = re.compile(
    r"\u7ed9\u6211|\u8bf7\u4f60|\u5e2e\u6211|\u6211\u8981|\u6211\u60f3|\u60f3\u8981|\u7ed9\u6211\u5236\u4f5c",
    re.IGNORECASE,
)


def _looks_like_generation(task: str) -> bool:
    task_norm = task.lower()
    if GENERATOR_PATTERN.search(task_norm):
        return True

    has_verb = any(verb in task_norm for verb in GENERATOR_VERBS)
    has_object = any(obj in task_norm for obj in GENERATION_OBJECTS)
    if has_verb and has_object:
        return True

    if MANDATE_PATTERN.search(task_norm) and has_object:
        return True

    explicit_keywords = (
        "\u751f\u6210",
        "\u5bfc\u51fa",
        "\u8f93\u51fa",
        "\u5236\u4f5c",
        "create",
        "build",
        "generate",
        "draw",
        "render",
        "export",
    )
    return any(word in task_norm for word in explicit_keywords)


PATTERNS: list[tuple[str, str, list[str], list[str], list[str], list[str]]] = [
    (
        "cevita-core",
        r"cevita|\u80fd\u529b\u8fdb\u5316\u4f53|capability evolution",
        ["cevita-startup"],
        ["local_execution"],
        ["four-layer-audit", "life-kernel-tick"],
        ["Load Cevita startup context and distinguish assisted, semi-automatic and automatic evolution."],
    ),
    (
        "chairman-files",
        r"word|wps|docx|ppt|pptx|excel|xlsx|pdf|\u6587\u4ef6|\u6587\u6863|\u62a5\u544a|\u62a5\u8868|mou|\u534f\u8bae|\u6587\u6848|\u9879\u76ee|doc|file|template|report|proposal|contract|agreement|statement|plan|pptx|word",
        ["chairman-file-quality", "quality-gate"],
        ["file_write", "local_execution"],
        ["quality-gate-strict", "render-preview", "chairman-file-style", "density-layout-check"],
        ["Use SimSun/Songti for Chinese and Times New Roman for English, numbers, URLs and currency."],
    ),
    (
        "visuals",
        r"image|logo|poster|render|diagram|mockup|visual|screenshot|thumbnail|graphic|photo",
        ["quality-gate"],
        ["file_write", "local_execution"],
        ["quality-gate-strict", "visual-preview", "pixel-or-render-check"],
        ["Preserve strong user-provided reference images before generating unrelated variants."],
    ),
    (
        "desktop-cad-browser",
        r"cad|freecad|chrome|browser|screenshot|open|window|desktop|operate|desktop app|freecad",
        ["computer-use", "cevita-startup"],
        ["desktop", "browser", "local_execution"],
        ["screenshot-evidence", "software-asset-check"],
        ["Check Cevita software asset memory before rediscovering local tools."],
    ),
    (
        "system-permission",
        r"permission|\u8d26\u53f7|\u7ba1\u7406\u5458|\u9501|admin|background|task|\u4e0b\u8f7d|onedrive|sogou|douyin|startup|system",
        ["cevita-startup"],
        ["system", "install", "local_execution"],
        ["permission-preflight", "reversible-plan"],
        ["Explain the blocking layer; do not say contact administrator for the Chairman's own computer."],
    ),
    (
        "package-release",
        r"\u6253\u5305|packaging|zip|sha256|release|installer|tester|skill|upload|update",
        ["cevita-startup", "quality-gate"],
        ["package_build", "file_write", "local_execution"],
        ["quality-gate-strict", "public-naming-scan", "smoke-tests", "package-content-check"],
        ["Test current source tree, not an older installed copy."],
    ),
    (
        "learning-research",
        r"\u7814\u7a76|\u5b66\u4e60|research|source|scrape|download|tool|course|courseware|market|trend",
        ["cevita-startup"],
        ["browser", "file_write", "local_execution"],
        ["source-registry", "learning-vault-audit"],
        ["Browse current sources when facts may have changed; store approved notes before claiming learning."],
    ),
    (
        "correction-loop",
        r"\u77ed\u8c03|error|fix|mistake|bad|later|optimize|iteration|\u4f18\u5316|\u5f02\u5e38",
        ["lesson-capture", "quality-gate"],
        ["file_write", "local_execution"],
        ["quality-gate-strict", "correction-memory", "rule-promotion", "next-output-verification"],
        ["Chairman corrections are training data and must become rules or checkers when repeated."],
    ),
]


def _ensure_generation_gates(routes: list[Route], task: str) -> None:
    if not _looks_like_generation(task):
        return

    for route in routes:
        if "quality-gate" in route.gates and "quality-gate-strict" not in route.gates:
            route.gates.append("quality-gate-strict")

        if route.name in {"chairman-files", "visuals", "package-release", "correction-loop", "learning-research"}:
            if "file_write" not in route.preflight_actions:
                route.preflight_actions.append("file_write")
            continue

        if "quality-gate" not in route.gates and "quality-gate-strict" not in route.gates:
            route.skills.append("quality-gate")
            route.gates.append("quality-gate")
            if "file_write" not in route.preflight_actions:
                route.preflight_actions.append("file_write")
            route.gates.append("quality-gate-strict")

        if "file_write" not in route.preflight_actions:
            route.preflight_actions.append("file_write")
        route.notes.append("Generation intent detected. Strict quality gate is required before delivery.")


def classify(task: str) -> list[Route]:
    routes: list[Route] = []
    for name, pattern, skills, actions, gates, notes in PATTERNS:
        if re.search(pattern, task, flags=re.IGNORECASE):
            routes.append(
                Route(
                    name=name,
                    reason=f"matched pattern: {pattern}",
                    skills=skills.copy(),
                    preflight_actions=actions.copy(),
                    gates=gates.copy(),
                    notes=notes.copy(),
                )
            )

    if not routes:
        routes.append(
            Route(
                name="general-chairman-task",
                reason="no specialized pattern matched",
                skills=["cevita-startup"],
                preflight_actions=["local_execution"],
                gates=["startup-context", "final-sanity-check"],
                notes=["Load Cevita context and choose the smallest safe workflow."],
            )
        )

    if _looks_like_generation(task):
        for route in routes:
            if "quality-gate" not in route.gates:
                route.gates.append("quality-gate")
            if "quality-gate-strict" not in route.gates:
                route.gates.append("quality-gate-strict")
            if "file_write" not in route.preflight_actions:
                route.preflight_actions.append("file_write")

            if "chairman-files" in route.name:
                if "render-preview" not in route.gates:
                    route.gates.append("render-preview")
                if "chairman-file-style" not in route.gates:
                    route.gates.append("chairman-file-style")
                if "density-layout-check" not in route.gates:
                    route.gates.append("density-layout-check")

            if "visuals" in route.name and "visual-preview" not in route.gates:
                route.gates.append("visual-preview")

            if route.name == "package-release":
                if "public-naming-scan" not in route.gates:
                    route.gates.append("public-naming-scan")
                if "smoke-tests" not in route.gates:
                    route.gates.append("smoke-tests")

        if all("quality-gate" not in r.gates and "quality-gate-strict" not in r.gates for r in routes):
            routes[0].skills.extend(["quality-gate"])
            routes[0].gates.extend(["quality-gate", "quality-gate-strict"])
            if "file_write" not in routes[0].preflight_actions:
                routes[0].preflight_actions.append("file_write")

    _ensure_generation_gates(routes, task)
    return routes


def merge_unique(routes: list[Route], field: str) -> list[str]:
    seen: set[str] = set()
    values: list[str] = []
    for route in routes:
        for item in getattr(route, field):
            if item not in seen:
                seen.add(item)
                values.append(item)
    return values


def build_payload(task: str, cwd: str) -> dict[str, object]:
    routes = classify(task)
    return {
        "task": task,
        "cwd": str(Path(cwd).resolve()) if cwd else "",
        "routes": [asdict(route) for route in routes],
        "required_skills": merge_unique(routes, "skills"),
        "preflight_actions": merge_unique(routes, "preflight_actions"),
        "quality_gates": merge_unique(routes, "gates"),
        "required_sequence": [
            "load_cevita_startup_context",
            "run_permission_preflight_for_listed_actions",
            "apply_required_skills_and_rules",
            "execute_task",
            "run_quality_gates",
            "capture_corrections_or_evidence",
            "run_cleanup_audit_and_life_tick_after_substantial_work",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Route a Chairman task through Cevita workflows.")
    parser.add_argument("--task", required=True)
    parser.add_argument("--cwd", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    payload = build_payload(args.task, args.cwd)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("Cevita route:")
        for route in payload["routes"]:
            print(f"- {route['name']}: {', '.join(route['gates'])}")


if __name__ == "__main__":
    main()

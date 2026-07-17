from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from .config import CevitaPaths
from .privacy import privacy_status
from .store import CevitaStore, utc_now


ROOTS = [
    ("startup", "启动加载 Startup"),
    ("memory_lock", "记忆锁死 Memory Lock"),
    ("permission", "权限预检 Permission"),
    ("quality_gate", "质量门 Quality Gate"),
    ("correction", "纠错学习 Correction"),
    ("learning_vault", "学习仓库 Learning Vault"),
    ("software_assets", "软件资产 Software Assets"),
    ("disk_stewardship", "磁盘管理 Disk Stewardship"),
    ("privacy_boundary", "隐私边界 Privacy Boundary"),
]

GROWTH_LEVELS = [
    {"id": "seed", "label": "Seed / 种子", "minimum_score": 0, "summary": "Cevita has identity, startup context and local memory roots."},
    {"id": "student", "label": "Student / 小学生", "minimum_score": 12, "summary": "Cevita can remember corrections and repeat known workflows."},
    {"id": "assistant", "label": "Assistant / 助理", "minimum_score": 28, "summary": "Cevita can use tools, permissions, quality gates and project context."},
    {"id": "specialist", "label": "Specialist / 专业人士", "minimum_score": 46, "summary": "Cevita converts learning, corrections and failures into reusable rules."},
    {"id": "expert", "label": "Expert / 专家", "minimum_score": 66, "summary": "Cevita builds durable domain capability from evidence and repeated delivery."},
    {"id": "doctor", "label": "Doctor-level / 博士级", "minimum_score": 82, "summary": "Cevita can reason from a deep local knowledge base with strong verification loops."},
    {"id": "industry_leader", "label": "Industry Leader / 行业领先者", "minimum_score": 96, "summary": "Cevita benchmarks the market, learns continuously and becomes a top domain operator."},
]


def _memory_rows(store: CevitaStore, limit: int) -> list[dict[str, Any]]:
    with store.connect() as conn:
        rows = conn.execute(
            "select * from memory where status = 'active' order by updated_at desc limit ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def _all_memory_counts(store: CevitaStore) -> dict[str, int]:
    with store.connect() as conn:
        rows = conn.execute("select type, count(*) as count from memory where status = 'active' group by type").fetchall()
        project_rows = conn.execute("select project, count(*) as count from memory where status = 'active' group by project").fetchall()
        audit_count = conn.execute("select count(*) as count from audit").fetchone()["count"]
        edge_count = conn.execute("select count(*) as count from edges").fetchone()["count"]
    counts = {str(row["type"]): int(row["count"]) for row in rows}
    counts["projects"] = len([row for row in project_rows if row["project"]])
    counts["audit"] = int(audit_count)
    counts["edges"] = int(edge_count)
    counts["total_memory"] = sum(int(row["count"]) for row in rows)
    return counts


def _project_stats(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    stats: dict[str, dict[str, Any]] = defaultdict(lambda: {"count": 0, "types": Counter(), "samples": []})
    for row in rows:
        project = str(row.get("project") or "global")
        stats[project]["count"] += 1
        stats[project]["types"][str(row.get("type") or "note")] += 1
        if len(stats[project]["samples"]) < 8:
            stats[project]["samples"].append(row)
    return stats


def _growth_score(counts: dict[str, int]) -> int:
    raw = (
        counts.get("lesson", 0) * 1.25
        + counts.get("correction", 0) * 0.9
        + counts.get("decision", 0) * 1.0
        + counts.get("fact", 0) * 0.45
        + counts.get("projects", 0) * 1.8
        + counts.get("edges", 0) * 0.12
        + counts.get("audit", 0) * 0.025
    )
    return max(0, min(100, int(raw)))


def _current_level(score: int) -> dict[str, Any]:
    current = GROWTH_LEVELS[0]
    for level in GROWTH_LEVELS:
        if score >= int(level["minimum_score"]):
            current = level
    next_level = None
    for level in GROWTH_LEVELS:
        if int(level["minimum_score"]) > score:
            next_level = level
            break
    payload = dict(current)
    payload["score"] = score
    payload["next_level"] = next_level
    payload["progress_to_next"] = 1.0 if not next_level else round(score / max(1, int(next_level["minimum_score"])), 3)
    return payload


def build_growth_trunk(paths: CevitaPaths, rows: list[dict[str, Any]], store: CevitaStore | None = None) -> dict[str, Any]:
    active_store = store or CevitaStore(paths)
    active_store.init()
    counts = _all_memory_counts(active_store)
    score = _growth_score(counts)
    level = _current_level(score)
    recent_learning = [
        str(row.get("text", ""))[:180]
        for row in rows
        if str(row.get("type", "")) in {"lesson", "correction", "fact"}
    ][:8]
    return {
        "id": "growth-trunk",
        "label": "能力进化主干 / Capability Evolution Trunk",
        "kind": "growth_trunk",
        "center": True,
        "mission": "Cevita grows from every task, correction, quality gate and delivery proof into a user-personalized capability agent.",
        "local_compute": "No token is consumed for local resident indexing. Cevita uses the computer's own CPU for low-intensity metadata scoring, rule updates and wisdom-tree growth. GPU is optional and runs only when owner consent, idle-state checks and a real local backend are all present.",
        "truth_boundary": "The score is evidence-backed local maturity, not a claim that the base AI model weights changed.",
        "current_level": level,
        "target_level": GROWTH_LEVELS[-1],
        "levels": GROWTH_LEVELS,
        "metrics": {
            "growth_score": score,
            "memory_records": counts.get("total_memory", 0),
            "lessons": counts.get("lesson", 0),
            "corrections": counts.get("correction", 0),
            "facts": counts.get("fact", 0),
            "decisions": counts.get("decision", 0),
            "projects": counts.get("projects", 0),
            "knowledge_edges": counts.get("edges", 0),
            "audit_records": counts.get("audit", 0),
        },
        "growth_loops": [
            {"id": "observe", "label": "Observe / 观察", "summary": "Resident ticks and quality gates observe local work evidence without reading private content by default."},
            {"id": "learn", "label": "Deep Learning / 深度学习", "summary": "Approved sources, corrections and task outcomes become learning-vault notes and local lessons."},
            {"id": "promote", "label": "Promote / 规则提升", "summary": "Repeated mistakes become rules, checkers, tests or workflow gates."},
            {"id": "verify", "label": "Verify / 验证", "summary": "Future tasks must pass self-check, quality gates and visual/package verification before claims are upgraded."},
            {"id": "lead", "label": "Lead / 领先", "summary": "The long-term target is expert and industry-leader capability in the user's real domains."},
        ],
        "recent_learning": recent_learning,
        "next_actions": [
            "Process approved learning queue items into local notes and memory.",
            "Promote repeated corrections into hard checks.",
            "Benchmark relevant domain leaders and store source-attributed lessons.",
            "Verify each package, document, website and visual output before delivery.",
        ],
    }


def build_memory_tree(paths: CevitaPaths, *, limit: int = 240) -> dict[str, Any]:
    store = CevitaStore(paths)
    store.init()
    rows = _memory_rows(store, limit)
    stats = _project_stats(rows)
    sorted_projects = sorted(stats.items(), key=lambda item: item[1]["count"], reverse=True)
    growth = build_growth_trunk(paths, rows, store=store)

    roots = [
        {
            "id": f"root-{key}",
            "label": label,
            "kind": "root",
            "strength": 1.0,
            "summary": "Cevita safety and capability root layer.",
        }
        for key, label in ROOTS
    ]

    trunks: list[dict[str, Any]] = []
    branches: list[dict[str, Any]] = []
    leaves: list[dict[str, Any]] = []
    strongest = max((int(data["count"]) for _, data in sorted_projects), default=1)
    for index, (project, data) in enumerate(sorted_projects):
        count = int(data["count"])
        trunk_id = f"project-{project}"
        trunks.append(
            {
                "id": trunk_id,
                "parent": growth["id"],
                "label": project,
                "kind": "trunk" if index < 3 else "branch_project",
                "thickness": max(0.18, min(1.0, count / max(1, strongest))),
                "memory_count": count,
                "summary": f"{project}: {count} local memory records.",
            }
        )
        for memory_type, type_count in data["types"].most_common():
            branch_id = f"{trunk_id}-{memory_type}"
            branches.append(
                {
                    "id": branch_id,
                    "parent": trunk_id,
                    "label": memory_type,
                    "kind": "task_branch",
                    "thickness": max(0.08, min(0.55, type_count / max(1, count))),
                    "memory_count": type_count,
                }
            )
        for sample in data["samples"]:
            leaves.append(
                {
                    "id": str(sample["id"]),
                    "parent": f"{trunk_id}-{sample['type']}",
                    "label": str(sample["type"]),
                    "kind": "memory_leaf",
                    "summary": str(sample["text"])[:220],
                    "created_at": sample.get("created_at"),
                    "source": sample.get("source"),
                }
            )

    tree = {
        "ok": True,
        "product": "Cevita / 能力进化体",
        "generated_at": utc_now(),
        "model": "resident-memory-tree-v3-one-consent-local-growth",
        "privacy": privacy_status(paths),
        "soil": {
            "label": "本地常驻安全土壤 / Local Resident Safety Soil",
            "local_only": True,
            "network_upload": False,
            "content_default": "metadata_only",
        },
        "growth": growth,
        "roots": roots,
        "trunks": trunks,
        "branches": branches,
        "leaves": leaves,
        "counts": {
            "roots": len(roots),
            "growth_levels": len(growth["levels"]),
            "trunks": len(trunks),
            "branches": len(branches),
            "leaves": len(leaves),
            "source_memories": len(rows),
        },
    }
    return tree


def export_memory_tree(paths: CevitaPaths, *, output_path: str | Path | None = None, limit: int = 240) -> dict[str, Any]:
    tree = build_memory_tree(paths, limit=limit)
    out = Path(output_path).expanduser() if output_path else paths.memory_tree_file
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(tree, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    tree["output_path"] = str(out)
    return tree

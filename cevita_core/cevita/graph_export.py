from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from .config import CevitaPaths
from .learning_vault import audit_learning_vault
from .store import CevitaStore


KIND_BY_MEMORY_TYPE = {
    "decision": "authority",
    "fact": "memory",
    "lesson": "learning",
    "correction": "quality",
    "note": "leaf",
    "source": "learning",
}


def _recent_edges(store: CevitaStore, node_ids: set[str]) -> list[dict[str, Any]]:
    if not node_ids:
        return []
    placeholders = ",".join("?" for _ in node_ids)
    with store.connect() as conn:
        rows = conn.execute(
            f"""
            select * from edges
            where from_id in ({placeholders}) and to_id in ({placeholders})
            order by created_at desc
            """,
            [*node_ids, *node_ids],
        ).fetchall()
    return [
        {
            "id": row["id"],
            "from": row["from_id"],
            "to": row["to_id"],
            "relation": row["relation"],
            "source": row["source"],
            "confidence": row["confidence"],
            "created_at": row["created_at"],
        }
        for row in rows
    ]


def build_neuron_graph(
    paths: CevitaPaths,
    project: str | None = None,
    limit: int = 40,
) -> dict[str, Any]:
    store = CevitaStore(paths)
    store.init()
    memories = store.recent_memories(project=project, limit=limit)
    vault = audit_learning_vault(paths)
    count = max(len(memories), 1)
    graph: dict[str, Any] = {
        "nodes": [
            {
                "id": "core",
                "label": "Cevita 核心",
                "kind": "core",
                "depth": 0,
                "radius": 0,
                "height": -2.1,
                "size": 0.36,
                "summary": "本机离线 Cevita 记忆核心：把权限、记忆、学习、个性和质量门连接成可生长的神经元系统。",
            },
            {
                "id": "learning-vault",
                "parent": "core",
                "label": "学习仓库",
                "kind": "learning",
                "depth": 1,
                "radius": 1.55,
                "height": -1.15,
                "angle": -0.55,
                "size": 0.22,
                "summary": f"Learning vault: {vault['queue_count']} queued tasks, {vault['source_registry_count']} sources, {vault['file_count']} files.",
            },
        ],
        "edges": [
            {
                "id": "core-to-learning-vault",
                "from": "core",
                "to": "learning-vault",
                "relation": "owns_local_learning_warehouse",
                "source": "graph-export",
                "confidence": 1.0,
            }
        ],
    }

    node_ids: set[str] = {"core", "learning-vault"}
    for index, row in enumerate(memories):
        angle = -math.pi + (math.tau * index / count)
        orbit = 2.25 + (index % 3) * 0.34
        height = -0.78 + (index % 7) * 0.33
        text = str(row["text"])
        memory_type = str(row["type"])
        node_id = str(row["id"])
        node_ids.add(node_id)
        graph["nodes"].append(
            {
                "id": node_id,
                "parent": "core",
                "label": f"{memory_type}: {row['project']}",
                "kind": KIND_BY_MEMORY_TYPE.get(memory_type, "leaf"),
                "depth": 1 if index < 9 else 2,
                "radius": orbit if index < 9 else orbit + 0.72,
                "height": height if index < 9 else height + 0.38,
                "angle": angle,
                "size": 0.16 if index < 9 else 0.105,
                "summary": text[:260],
                "sequence": index,
            }
        )
        graph["edges"].append(
            {
                "id": f"core-to-{node_id}",
                "from": "core",
                "to": node_id,
                "relation": "contains",
                "source": "graph-export",
                "confidence": 1.0,
            }
        )

    graph["edges"].extend(_recent_edges(store, node_ids))
    return graph


def export_neuron_graph(
    paths: CevitaPaths,
    project: str | None = None,
    limit: int = 40,
    output_path: str | Path | None = None,
) -> dict[str, Any]:
    graph = build_neuron_graph(paths, project=project, limit=limit)
    written_path: str | None = None
    if output_path:
        path = Path(output_path).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + "\n", encoding="utf-8-sig", newline="\n")
        written_path = str(path)
    return {"graph": graph, "output_path": written_path}


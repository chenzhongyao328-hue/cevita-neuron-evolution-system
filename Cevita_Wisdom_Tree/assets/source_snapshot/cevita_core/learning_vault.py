from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .config import CevitaPaths
from .local_learning import keyword_summary
from .store import MemoryRecord, CevitaStore


MAX_FETCH_BYTES = 2_000_000

OFFICIAL_BENCHMARK_SOURCES: list[dict[str, str]] = [
    {
        "name": "Letta / MemGPT",
        "url": "https://www.letta.com/",
        "lesson": "agent memory, identity, persona and capability state should be explicit and durable",
    },
    {
        "name": "Pieces Long-Term Memory",
        "url": "https://pieces.app/features/long-term-memory",
        "lesson": "local workflow context should be captured as searchable, time-aware memory",
    },
    {
        "name": "Microsoft Recall",
        "url": "https://support.microsoft.com/en-us/windows/retrace-your-steps-with-recall-aa03f8a0-a78b-4b3e-b0a1-2eb8ac48701c",
        "lesson": "desktop timeline memory must be local-first, searchable, auditable and user-controlled",
    },
    {
        "name": "Apple Private Cloud Compute",
        "url": "https://security.apple.com/blog/private-cloud-compute/",
        "lesson": "personal context can be useful only when privacy architecture and auditability are designed first",
    },
    {
        "name": "Google Project Astra",
        "url": "https://deepmind.google/models/project-astra/",
        "lesson": "multimodal assistants need real-time visual, audio and environment understanding",
    },
    {
        "name": "Anthropic Computer Use",
        "url": "https://docs.anthropic.com/en/docs/agents-and-tools/tool-use/computer-use-tool",
        "lesson": "computer-operation agents need explicit screenshots, actions, safety limits and recovery loops",
    },
    {
        "name": "OpenAI Agents / Computer Use",
        "url": "https://platform.openai.com/docs/guides/tools-computer-use",
        "lesson": "tool-using agents should keep actions observable, reversible and gated by task risk",
    },
    {
        "name": "LangGraph Memory",
        "url": "https://docs.langchain.com/oss/python/concepts/memory",
        "lesson": "agent memory should separate short-term thread state from long-term cross-session memory",
    },
]


CAPABILITY_TRACKS: list[dict[str, Any]] = [
    {
        "id": "human_aesthetic",
        "cn": "仿人审美",
        "en": "Human-like design taste",
        "triggers": ["ppt", "presentation", "logo", "design", "layout", "image", "cad", "图", "设计", "排版", "审美", "立面"],
        "learning_goal": "Build reusable layout, visual hierarchy, font, spacing, and preview-check rules from corrected deliverables.",
    },
    {
        "id": "memory_lock",
        "cn": "记忆锁死",
        "en": "Persistent memory continuity",
        "triggers": ["memory", "remember", "startup", "context", "记忆", "断片", "连续", "全系统"],
        "learning_goal": "Keep durable facts, corrections, software assets, and project state loaded across sessions.",
    },
    {
        "id": "knowledge_inventory",
        "cn": "知识库存",
        "en": "Local knowledge inventory",
        "triggers": ["learn", "download", "research", "source", "教材", "资料", "下载", "学习", "网站", "数据"],
        "learning_goal": "Turn trusted resources into local indexed notes so future tasks do not start from zero.",
    },
    {
        "id": "user_habits",
        "cn": "用户习惯",
        "en": "User habit model",
        "triggers": ["preference", "chairman", "habit", "style", "习惯", "主席", "字体", "喜欢", "不要"],
        "learning_goal": "Promote user corrections into stable style and workflow rules.",
    },
    {
        "id": "context_continuity",
        "cn": "上下文连续",
        "en": "Context continuity",
        "triggers": ["project", "thread", "conversation", "mou", "ppt", "项目", "对话", "上下文", "继续"],
        "learning_goal": "Connect recent tasks, accepted files, and next actions through project cards and memory search.",
    },
    {
        "id": "deep_learning_loop",
        "cn": "深度学习",
        "en": "Self-learning loop",
        "triggers": ["evolve", "improve", "self", "learn", "进化", "升级", "深度学习", "更聪明"],
        "learning_goal": "Plan learning, ingest sources, summarize lessons, add rules, and verify with self-checks.",
    },
    {
        "id": "market_benchmarking",
        "cn": "市场竞品学习",
        "en": "Competitive capability benchmarking",
        "triggers": [
            "benchmark",
            "competitor",
            "market",
            "letta",
            "pieces",
            "recall",
            "astra",
            "claude",
            "openai",
            "langgraph",
            "apple intelligence",
            "竞品",
            "市场",
            "全网",
            "借鉴",
            "别人",
            "更牛",
            "同类",
        ],
        "learning_goal": "Track stronger official agent-memory, desktop-memory, privacy, multimodal, and computer-use systems; convert useful patterns into Cevita rules, tools, quality gates, and release tasks.",
    },
    {
        "id": "global_view",
        "cn": "全局观",
        "en": "Global task understanding",
        "triggers": ["business", "strategy", "global", "association", "整体", "全局", "业务", "协会"],
        "learning_goal": "Maintain business map, project cards, and cross-project decisions.",
    },
    {
        "id": "content_self_check",
        "cn": "内容自检",
        "en": "Deliverable quality gates",
        "triggers": ["check", "preview", "quality", "ppt", "word", "pdf", "自检", "预览", "咬住", "错"],
        "learning_goal": "Render or inspect outputs before delivery and convert failures into gates.",
    },
    {
        "id": "disk_stewardship",
        "cn": "磁盘管理",
        "en": "Disk stewardship",
        "triggers": ["disk", "cleanup", "cache", "c drive", "磁盘", "缓存", "C盘", "清理"],
        "learning_goal": "Audit generated files, cache candidates, and archive or clean safely.",
    },
    {
        "id": "permission_decision",
        "cn": "权限决策",
        "en": "Owner-directed permission execution",
        "triggers": ["admin", "permission", "uac", "blocked", "管理员", "权限", "阻止", "执行器"],
        "learning_goal": "Use owner-confirmed preflight and task runner paths instead of false admin claims.",
    },
    {
        "id": "software_asset_memory",
        "cn": "软件资产记忆",
        "en": "Software asset memory",
        "triggers": ["freecad", "cad", "wps", "chrome", "software", "软件", "安装", "打开"],
        "learning_goal": "Remember installed tools, paths, capabilities, and known automation limits.",
    },
    {
        "id": "self_evolution_purification",
        "cn": "自我进化净化",
        "en": "Self-evolution and self-purification",
        "triggers": ["self-evolution", "self-purification", "evolve", "purify", "upgrade", "自我进化", "自我净化", "升级", "反复犯错"],
        "learning_goal": "Observe failures, capture corrections, promote repeated mistakes into hard rules or checkers, verify the next output, and report the loop mode honestly.",
    },
    {
        "id": "life_kernel",
        "cn": "生命内核",
        "en": "Life Kernel",
        "triggers": [
            "life kernel",
            "life-state",
            "emotion",
            "survival",
            "health score",
            "生命内核",
            "生命感",
            "情绪",
            "生存压力",
            "健康分",
            "危机感",
        ],
        "learning_goal": "Maintain identity continuity, health score, emotion-like state, survival pressure, learning debt, daily self-repair actions and strict safety boundaries.",
    },
    {
        "id": "all_file_layout_gates",
        "cn": "全文件排版闸门",
        "en": "All-file layout gates",
        "triggers": ["table", "width", "word", "excel", "ppt", "pdf", "layout", "表格", "列宽", "平均", "咬住", "空白", "行数"],
        "learning_goal": "Apply Chairman layout rules across Word, Excel, PPT, PDF, images and webpages: no lazy equal-width tables, balance wrapped lines, and use empty space before delivery.",
    },
]


@dataclass
class VaultTask:
    id: str
    created_at: str
    project: str
    capability_id: str
    capability_cn: str
    capability_en: str
    question: str
    reason: str
    suggested_sources: list[str]
    status: str = "planned"
    budget: dict[str, Any] | None = None


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slugify(text: str, fallback: str = "item") -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff.-]+", "-", text.strip(), flags=re.UNICODE).strip("-._")
    cleaned = cleaned[:80]
    return cleaned or fallback


def short_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()[:12]


def append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def repair_learning_manifest(paths: CevitaPaths) -> None:
    payload: dict[str, Any] = {}
    if paths.vault_manifest.exists():
        try:
            payload = json.loads(paths.vault_manifest.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError:
            payload = {}
    payload.update(
        {
            "version": max(int(payload.get("version", 1) or 1), 2),
            "product": "Cevita",
            "public_name": "Cevita / 能力进化体",
            "full_system_name": "Cevita Neuron Evolution System / 能力进化体神经元养成系统",
            "capability_tracks": CAPABILITY_TRACKS,
            "official_benchmark_sources": OFFICIAL_BENCHMARK_SOURCES,
            "policy": {
                **payload.get("policy", {}),
                "uncontrolled_background_downloads": False,
                "source_attribution_required": True,
                "max_fetch_bytes": MAX_FETCH_BYTES,
                "cleanup_auditable": True,
                "quality_gate_evidence_required": True,
            },
        }
    )
    paths.vault_manifest.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8-sig",
        newline="\n",
    )


def init_learning_vault(paths: CevitaPaths) -> dict[str, Any]:
    for path in [
        paths.vault,
        paths.vault_sources,
        paths.vault_notes,
        paths.vault_plans,
        paths.vault_downloads,
        paths.vault_index,
    ]:
        path.mkdir(parents=True, exist_ok=True)
    if not paths.vault_manifest.exists():
        paths.vault_manifest.write_text(
            json.dumps(
                {
                    "version": 1,
                    "product": "Cevita",
                    "public_name": "Cevita / 能力进化体",
                    "created_at": utc_now(),
                    "capability_tracks": CAPABILITY_TRACKS,
                    "official_benchmark_sources": OFFICIAL_BENCHMARK_SOURCES,
                    "policy": {
                        "uncontrolled_background_downloads": False,
                        "source_attribution_required": True,
                        "max_fetch_bytes": MAX_FETCH_BYTES,
                        "cleanup_auditable": True,
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8-sig",
            newline="\n",
        )
    repair_learning_manifest(paths)
    if not paths.vault_queue.exists():
        paths.vault_queue.write_text("", encoding="utf-8")
    if not paths.vault_source_registry.exists():
        paths.vault_source_registry.write_text("", encoding="utf-8")
    readme = paths.vault / "README.md"
    if not readme.exists():
        readme.write_text(
            "# Cevita Learning Vault\n\n"
            "This is Cevita's local-first learning warehouse. It stores approved sources, notes, learning plans, "
            "downloaded public resources, and source indexes. Fetching is size-limited and audited; uncontrolled "
            "background downloading is disabled by design.\n",
            encoding="utf-8-sig",
            newline="\n",
        )
    return audit_learning_vault(paths)


def _count_jsonl(path: Path) -> int:
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        return sum(1 for line in handle if line.strip())


def _read_jsonl_objects(path: Path) -> tuple[list[dict[str, Any]], int]:
    objects: list[dict[str, Any]] = []
    bad_lines = 0
    if not path.exists():
        return objects, bad_lines
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                payload = json.loads(line)
                if isinstance(payload, dict):
                    objects.append(payload)
                else:
                    bad_lines += 1
            except json.JSONDecodeError:
                bad_lines += 1
    return objects, bad_lines


def _queue_status_file(paths: CevitaPaths) -> Path:
    return paths.vault_index / "learning_queue_status.json"


def _knowledge_index_file(paths: CevitaPaths) -> Path:
    return paths.vault_index / "knowledge_index.jsonl"


def _read_queue_status(paths: CevitaPaths) -> dict[str, Any]:
    status_path = _queue_status_file(paths)
    if not status_path.exists():
        return {"version": 1, "product": "Cevita", "tasks": {}}
    try:
        payload = json.loads(status_path.read_text(encoding="utf-8-sig"))
        if isinstance(payload, dict):
            payload.setdefault("version", 1)
            payload.setdefault("product", "Cevita")
            payload.setdefault("tasks", {})
            if isinstance(payload["tasks"], dict):
                return payload
    except json.JSONDecodeError:
        pass
    return {"version": 1, "product": "Cevita", "tasks": {}}


def _write_queue_status(paths: CevitaPaths, payload: dict[str, Any]) -> None:
    status_path = _queue_status_file(paths)
    status_path.parent.mkdir(parents=True, exist_ok=True)
    payload["updated_at"] = utc_now()
    status_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8-sig", newline="\n")


def _task_key(task: dict[str, Any]) -> str:
    return str(task.get("id") or f"learn-{short_hash(json.dumps(task, ensure_ascii=False, sort_keys=True))}")


def _source_score(task_text: str, metadata: dict[str, Any]) -> int:
    haystack = " ".join(
        str(metadata.get(key, ""))
        for key in ["id", "title", "source", "url", "project", "text_path", "raw_path"]
    )
    tags = metadata.get("tags", [])
    if isinstance(tags, list):
        haystack += " " + " ".join(str(tag) for tag in tags)
    lower_haystack = haystack.lower()
    return sum(1 for token in keyword_summary([task_text], limit=24) if token.lower() in lower_haystack)


def _matched_sources(paths: CevitaPaths, task: dict[str, Any], limit: int = 5) -> list[dict[str, Any]]:
    registry, _ = _read_jsonl_objects(paths.vault_source_registry)
    if not registry:
        return []
    task_text = " ".join(
        [
            str(task.get("capability_id", "")),
            str(task.get("capability_cn", "")),
            str(task.get("capability_en", "")),
            str(task.get("question", "")),
            str(task.get("reason", "")),
            " ".join(str(item) for item in task.get("suggested_sources", []) if isinstance(task.get("suggested_sources", []), list)),
        ]
    )
    ranked = sorted(
        ((item, _source_score(task_text, item)) for item in registry),
        key=lambda pair: (pair[1], str(pair[0].get("created_at", ""))),
        reverse=True,
    )
    selected = [item for item, score in ranked if score > 0][:limit]
    return selected or [item for item, _ in ranked[:limit]]


def _task_note_text(
    task: dict[str, Any],
    *,
    sources: list[dict[str, Any]],
    memories: list[dict[str, Any]],
    keywords: list[str],
) -> str:
    lines = [
        "# Cevita Learning Note",
        "",
        f"- Task id: `{_task_key(task)}`",
        f"- Project: `{task.get('project', 'global')}`",
        f"- Capability: {task.get('capability_cn', '')} / {task.get('capability_en', '')}",
        f"- Processed at: {utc_now()}",
        "",
        "## Question",
        str(task.get("question", "")).strip(),
        "",
        "## Learning Reason",
        str(task.get("reason", "")).strip(),
        "",
        "## Local Sources Used",
    ]
    if sources:
        for item in sources:
            path = item.get("text_path") or item.get("raw_path") or item.get("metadata_path") or ""
            lines.append(f"- {item.get('title') or item.get('source') or item.get('id')}: {path}")
    else:
        lines.append("- No local source matched yet. The task remains usable as a learning debt item.")
    lines.extend(["", "## Relevant Memory Evidence"])
    if memories:
        for item in memories[:6]:
            text = str(item.get("text", "")).replace("\n", " ")
            lines.append(f"- [{item.get('type')}/{item.get('project')}] {text[:240]}")
    else:
        lines.append("- No matching durable memory found.")
    lines.extend(
        [
            "",
            "## Extracted Keywords",
            ", ".join(keywords) if keywords else "none",
            "",
            "## Reusable Rule Candidate",
            (
                f"For `{task.get('capability_id', 'unknown')}`, Cevita should connect queued learning tasks "
                "to local sources, durable memory, explicit rules, and a future quality gate before claiming capability growth."
            ),
            "",
            "## Next Verification",
            "- Search this knowledge index before similar future tasks.",
            "- If the same failure repeats, promote this note into a hard checker or workflow gate.",
        ]
    )
    return "\n".join(lines) + "\n"


def process_learning_queue(
    paths: CevitaPaths,
    store: CevitaStore,
    *,
    project: str | None = None,
    limit: int = 5,
    dry_run: bool = False,
) -> dict[str, Any]:
    init_learning_vault(paths)
    queue, bad_lines = _read_jsonl_objects(paths.vault_queue)
    status_payload = _read_queue_status(paths)
    status_tasks = status_payload.setdefault("tasks", {})
    if not isinstance(status_tasks, dict):
        status_tasks = {}
        status_payload["tasks"] = status_tasks

    pending = []
    for task in queue:
        task_id = _task_key(task)
        current = status_tasks.get(task_id, {})
        current_status = current.get("status") if isinstance(current, dict) else ""
        task_status = str(task.get("status", "planned"))
        if project and task.get("project") != project:
            continue
        if current_status in {"processed", "skipped"}:
            continue
        if task_status not in {"planned", "queued", "retry"}:
            continue
        pending.append(task)

    selected = pending[: max(0, limit)]
    processed: list[dict[str, Any]] = []
    if not dry_run:
        store.init()
        for task in selected:
            task_id = _task_key(task)
            query = " ".join(
                [
                    str(task.get("capability_cn", "")),
                    str(task.get("capability_en", "")),
                    str(task.get("question", "")),
                    str(task.get("reason", "")),
                ]
            )
            sources = _matched_sources(paths, task, limit=5)
            memories = store.search_memory(query=query, project=task.get("project") or project, limit=6)
            source_texts = [
                " ".join(str(item.get(key, "")) for key in ["title", "source", "url", "text_path", "raw_path"])
                for item in sources
            ]
            memory_texts = [str(item.get("text", "")) for item in memories]
            keywords = keyword_summary([query, *source_texts, *memory_texts], limit=24)
            note_text = _task_note_text(task, sources=sources, memories=memories, keywords=keywords)
            note_dir = paths.vault_notes / datetime.now().strftime("%Y%m%d")
            note_dir.mkdir(parents=True, exist_ok=True)
            note_path = note_dir / f"{slugify(task_id)}.md"
            note_path.write_text(note_text, encoding="utf-8-sig", newline="\n")
            index_item = {
                "id": f"ki-{short_hash(task_id + note_text[:400])}",
                "task_id": task_id,
                "project": task.get("project", project or "global"),
                "capability_id": task.get("capability_id"),
                "capability_cn": task.get("capability_cn"),
                "capability_en": task.get("capability_en"),
                "note_path": str(note_path),
                "keywords": keywords,
                "source_ids": [item.get("id") for item in sources if item.get("id")],
                "memory_ids": [item.get("id") for item in memories if item.get("id")],
                "indexed_at": utc_now(),
                "status": "processed",
            }
            append_jsonl(_knowledge_index_file(paths), index_item)
            memory_id = store.add_memory(
                MemoryRecord(
                    type="lesson",
                    project=str(task.get("project", project or "global")),
                    text=(
                        f"Cevita processed learning task {task_id}: "
                        f"{task.get('capability_cn', '')} / {task.get('capability_en', '')}. "
                        f"Knowledge note: {note_path}"
                    ),
                    source="learning-vault-process-queue",
                    confidence=0.84,
                    metadata=index_item,
                )
            )
            status_tasks[task_id] = {
                "status": "processed",
                "processed_at": utc_now(),
                "note_path": str(note_path),
                "knowledge_index_id": index_item["id"],
                "memory_id": memory_id,
            }
            processed.append({**index_item, "memory_id": memory_id})
        _write_queue_status(paths, status_payload)

    processed_count = len([item for item in status_tasks.values() if isinstance(item, dict) and item.get("status") == "processed"])
    result = {
        "ok": True,
        "dry_run": dry_run,
        "project": project,
        "limit": limit,
        "queue_total": len(queue),
        "queue_bad_lines": bad_lines,
        "pending_before": len(pending),
        "selected_count": len(selected),
        "processed_count": len(processed),
        "processed_total": processed_count,
        "pending_after": max(0, len(pending) - len(selected)) if not dry_run else len(pending),
        "status_file": str(_queue_status_file(paths)),
        "knowledge_index_file": str(_knowledge_index_file(paths)),
        "processed": processed,
        "selected_preview": selected if dry_run else [],
    }
    if not dry_run:
        audit_id = store.write_audit(
            event="learning_vault.process_queue",
            action="file.write",
            target=str(paths.vault),
            risk_level="L1",
            result="ok",
            reason="Cevita learning queue processed into local knowledge notes and index",
            evidence=[result["status_file"], result["knowledge_index_file"], *[item["note_path"] for item in processed]],
        )
        result["audit_id"] = audit_id
    return result


def audit_learning_vault(paths: CevitaPaths) -> dict[str, Any]:
    manifest: dict[str, Any] = {}
    if paths.vault_manifest.exists():
        try:
            manifest = json.loads(paths.vault_manifest.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError:
            manifest = {}
    track_ids = {
        str(track.get("id"))
        for track in manifest.get("capability_tracks", [])
        if isinstance(track, dict)
    }
    official_sources = manifest.get("official_benchmark_sources", [])
    files = [path for path in paths.vault.rglob("*") if path.is_file()] if paths.vault.exists() else []
    total_bytes = sum(path.stat().st_size for path in files)
    queue, bad_lines = _read_jsonl_objects(paths.vault_queue)
    status_payload = _read_queue_status(paths)
    status_tasks = status_payload.get("tasks", {}) if isinstance(status_payload.get("tasks"), dict) else {}
    processed_total = len([item for item in status_tasks.values() if isinstance(item, dict) and item.get("status") == "processed"])
    pending_total = len(queue) - processed_total
    return {
        "ok": paths.vault.exists() and paths.vault_manifest.exists(),
        "vault": str(paths.vault),
        "manifest": str(paths.vault_manifest),
        "sources": str(paths.vault_sources),
        "notes": str(paths.vault_notes),
        "plans": str(paths.vault_plans),
        "downloads": str(paths.vault_downloads),
        "index": str(paths.vault_index),
        "file_count": len(files),
        "total_bytes": total_bytes,
        "queue_count": _count_jsonl(paths.vault_queue),
        "queue_valid_count": len(queue),
        "queue_bad_lines": bad_lines,
        "queue_processed_count": processed_total,
        "queue_pending_count": max(0, pending_total),
        "knowledge_index_count": _count_jsonl(_knowledge_index_file(paths)),
        "source_registry_count": _count_jsonl(paths.vault_source_registry),
        "capability_track_count": len(track_ids),
        "market_benchmarking_track": "market_benchmarking" in track_ids,
        "official_benchmark_source_count": len(official_sources) if isinstance(official_sources, list) else 0,
    }


def benchmark_sources() -> list[dict[str, str]]:
    return [dict(item) for item in OFFICIAL_BENCHMARK_SOURCES]


def _benchmark_snapshot_text() -> str:
    lines = [
        "Cevita Competitive Benchmarking Snapshot",
        f"Created at: {utc_now()}",
        "",
        "Purpose:",
        "Turn official lessons from stronger agent-memory, desktop-memory, privacy, multimodal and computer-use systems into Cevita's local learning vault, rules, checkers and release tasks.",
        "",
        "Official source lessons:",
    ]
    for index, item in enumerate(OFFICIAL_BENCHMARK_SOURCES, start=1):
        lines.extend(
            [
                f"{index}. {item['name']}",
                f"   URL: {item['url']}",
                f"   Lesson: {item['lesson']}",
            ]
        )
    lines.extend(
        [
            "",
            "Cevita integration rules:",
            "- Memory cannot be only chat recall; it must become local source records, project memory, rules, checkers and quality gates.",
            "- Competitor learning must use official or primary sources first, with source attribution and local audit evidence.",
            "- Desktop memory and software asset memory must stay user-controlled, searchable, removable and permission-aware.",
            "- Computer-use actions must remain observable, risk-classified, recoverable and gated by the Chairman's authorization.",
            "- Multimodal, CAD, file and browser work must produce preview or test evidence before final delivery.",
            "- Privacy architecture comes before convenience: no uncontrolled background crawling, secret capture or hidden upload.",
            "",
            "Next engineering actions:",
            "- Keep market_benchmarking as a formal capability-neuron track.",
            "- Add benchmark-status and benchmark-sync entrypoints for CLI/MCP users.",
            "- Convert repeated Chairman corrections into hard gates before claiming self-evolution.",
            "- Include this benchmark loop in external tester packages so new machines inherit the same learning direction.",
        ]
    )
    return "\n".join(lines) + "\n"


def benchmark_status(paths: CevitaPaths) -> dict[str, Any]:
    vault = init_learning_vault(paths)
    return {
        "ok": True,
        "track_id": "market_benchmarking",
        "track_present": bool(vault.get("market_benchmarking_track")),
        "official_source_count": len(OFFICIAL_BENCHMARK_SOURCES),
        "official_sources": benchmark_sources(),
        "vault": vault,
        "recommended_next_command": "benchmark-sync --project cevita",
    }


def sync_benchmark_learning(
    paths: CevitaPaths,
    store: CevitaStore,
    project: str = "cevita",
    task: str = "",
) -> dict[str, Any]:
    init_learning_vault(paths)
    snapshot = _benchmark_snapshot_text()
    source = ingest_text(
        paths,
        store,
        title=f"Cevita competitive benchmarking snapshot {datetime.now().strftime('%Y-%m-%d')}",
        text=snapshot,
        source="official-source-benchmark-sync",
        project=project,
        tags=[
            "market-benchmarking",
            "official-sources",
            "self-evolution",
            "computer-use",
            "memory",
            "privacy",
        ],
    )
    plan_task = task.strip() or (
        "Integrate official benchmark lessons from Letta, Pieces, Microsoft Recall, "
        "Apple Private Cloud Compute, Google Project Astra, Anthropic Computer Use, "
        "OpenAI Computer Use and LangGraph Memory into Cevita memory, privacy, "
        "multimodal, computer-use, self-evolution and quality-gate workflows."
    )
    plan = create_learning_plan(
        paths,
        store,
        task=plan_task,
        project=project,
        limit=8,
    )
    memory_id = store.add_memory(
        MemoryRecord(
            type="decision",
            project=project,
            text=(
                "Cevita benchmark sync completed: official competitor lessons were "
                "ingested into the learning vault and converted into a queued evolution plan."
            ),
            source="benchmark-sync",
            confidence=0.88,
            metadata={
                "source_id": source["source_id"],
                "source_count": len(OFFICIAL_BENCHMARK_SOURCES),
                "plan_path": plan.get("plan_path"),
                "official_sources": benchmark_sources(),
            },
        )
    )
    audit_id = store.write_audit(
        event="learning_vault.benchmark_sync",
        action="memory.add",
        target=str(paths.vault),
        risk_level="L1",
        result="ok",
        reason="official benchmark lessons synced into learning vault and queued as Cevita evolution work",
        evidence=[source["source_id"], str(source["text_path"]), str(plan.get("plan_path", "")), memory_id],
    )
    return {
        "ok": True,
        "project": project,
        "official_source_count": len(OFFICIAL_BENCHMARK_SOURCES),
        "official_sources": benchmark_sources(),
        "benchmark_source": source,
        "learning_plan": plan,
        "memory_id": memory_id,
        "audit_id": audit_id,
    }


def _track_score(track: dict[str, Any], text: str) -> int:
    lower = text.lower()
    return sum(1 for trigger in track["triggers"] if trigger.lower() in lower)


def _source_suggestions(track_id: str) -> list[str]:
    by_track = {
        "human_aesthetic": ["user-corrected PPT/Word/CAD previews", "design-system notes", "rendered preview failures"],
        "knowledge_inventory": ["official websites", "public PDFs", "local textbooks", "industry reports"],
        "permission_decision": ["Windows Task Scheduler docs", "local permission audit logs", "Cevita admin runner reports"],
        "software_asset_memory": ["installed application paths", "automation smoke tests", "desktop screenshots"],
        "content_self_check": ["rendered previews", "quality gate JSON reports", "Chairman corrections"],
        "market_benchmarking": [item["url"] for item in OFFICIAL_BENCHMARK_SOURCES],
    }
    return by_track.get(track_id, ["Chairman corrections", "local project artifacts", "trusted public sources"])


def create_learning_plan(
    paths: CevitaPaths,
    store: CevitaStore,
    task: str,
    project: str = "global",
    limit: int = 8,
) -> dict[str, Any]:
    init_learning_vault(paths)
    recent = store.recent_memories(project=project, limit=12)
    recent_texts = [str(item["text"]) for item in recent]
    combined = f"{task}\n" + "\n".join(recent_texts)
    ranked = sorted(
        ((track, _track_score(track, combined)) for track in CAPABILITY_TRACKS),
        key=lambda item: item[1],
        reverse=True,
    )
    selected = [track for track, score in ranked if score > 0][:limit]
    if not selected:
        selected = [track for track, _ in ranked[: min(limit, 5)]]

    keywords = keyword_summary([combined], limit=18)
    now = utc_now()
    tasks: list[VaultTask] = []
    for track in selected:
        task_id = f"learn-{datetime.now().strftime('%Y%m%d')}-{track['id']}-{short_hash(task + track['id'])[:6]}"
        tasks.append(
            VaultTask(
                id=task_id,
                created_at=now,
                project=project,
                capability_id=track["id"],
                capability_cn=track["cn"],
                capability_en=track["en"],
                question=f"How should Cevita improve {track['cn']} / {track['en']} for: {task}",
                reason=track["learning_goal"],
                suggested_sources=_source_suggestions(track["id"]),
                budget={
                    "max_fetch_bytes_per_source": MAX_FETCH_BYTES,
                    "network_policy": "manual-or-approved only",
                    "token_policy": "prefer local indexing and summaries; avoid repeated online lookup",
                },
            )
        )

    plan = {
        "ok": True,
        "created_at": now,
        "project": project,
        "task": task,
        "keywords": keywords,
        "tasks": [asdict(item) for item in tasks],
    }
    plan_path = paths.vault_plans / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{slugify(project)}-learning-plan.json"
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8-sig", newline="\n")
    for item in plan["tasks"]:
        append_jsonl(paths.vault_queue, item)

    memory_id = store.add_memory(
        MemoryRecord(
            type="decision",
            project=project,
            text=(
                f"Cevita learning plan created for task: {task}. "
                f"Tracks: {', '.join(item.capability_cn for item in tasks)}. "
                f"Plan path: {plan_path}"
            ),
            source="learning-vault-plan",
            confidence=0.86,
            metadata={"plan_path": str(plan_path), "task_count": len(tasks), "keywords": keywords},
        )
    )
    audit_id = store.write_audit(
        event="learning_vault.plan",
        action="memory.add",
        target=str(plan_path),
        risk_level="L1",
        result="ok",
        reason="Cevita learning plan created and queued",
        evidence=[memory_id, str(plan_path)],
    )
    plan["plan_path"] = str(plan_path)
    plan["memory_id"] = memory_id
    plan["audit_id"] = audit_id
    return plan


def ingest_text(
    paths: CevitaPaths,
    store: CevitaStore,
    title: str,
    text: str,
    source: str,
    project: str = "global",
    tags: list[str] | None = None,
) -> dict[str, Any]:
    init_learning_vault(paths)
    now = utc_now()
    source_id = f"src-{short_hash(source + title + text[:200])}"
    folder = paths.vault_sources / datetime.now().strftime("%Y%m%d") / source_id
    folder.mkdir(parents=True, exist_ok=True)
    text_path = folder / f"{slugify(title, 'source')}.txt"
    meta_path = folder / "metadata.json"
    text_path.write_text(text, encoding="utf-8-sig", newline="\n")
    metadata = {
        "id": source_id,
        "title": title,
        "source": source,
        "project": project,
        "tags": tags or [],
        "created_at": now,
        "text_path": str(text_path),
        "bytes": text_path.stat().st_size,
        "summary_keywords": keyword_summary([text], limit=20),
    }
    meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8-sig", newline="\n")
    append_jsonl(paths.vault_source_registry, metadata)
    memory_id = store.add_memory(
        MemoryRecord(
            type="fact",
            project=project,
            text=f"Cevita learning vault ingested source: {title}. Source: {source}. File: {text_path}",
            source="learning-vault-ingest",
            confidence=0.82,
            metadata=metadata,
        )
    )
    audit_id = store.write_audit(
        event="learning_vault.ingest_text",
        action="file.write",
        target=str(text_path),
        risk_level="L1",
        result="ok",
        reason="text source ingested into learning vault",
        evidence=[memory_id, str(text_path), str(meta_path)],
    )
    return {"ok": True, "source_id": source_id, "text_path": str(text_path), "metadata_path": str(meta_path), "memory_id": memory_id, "audit_id": audit_id}


def fetch_url(
    paths: CevitaPaths,
    store: CevitaStore,
    url: str,
    project: str = "global",
    title: str | None = None,
    tags: list[str] | None = None,
    max_bytes: int = MAX_FETCH_BYTES,
) -> dict[str, Any]:
    init_learning_vault(paths)
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("url must be an http or https URL")
    if max_bytes <= 0 or max_bytes > 20_000_000:
        raise ValueError("max_bytes must be between 1 and 20,000,000")

    request = Request(url, headers={"User-Agent": "CevitaLearningVault/0.1 (+local-first; source-attributed)"})
    try:
        with urlopen(request, timeout=20) as response:
            content_type = response.headers.get("Content-Type", "")
            data = response.read(max_bytes + 1)
    except URLError as exc:
        raise RuntimeError(f"failed to fetch URL: {exc}") from exc
    truncated = len(data) > max_bytes
    data = data[:max_bytes]

    source_id = f"url-{short_hash(url)}"
    folder = paths.vault_downloads / datetime.now().strftime("%Y%m%d") / source_id
    folder.mkdir(parents=True, exist_ok=True)
    suffix = Path(parsed.path).suffix[:12] or ".bin"
    raw_path = folder / f"download{suffix}"
    meta_path = folder / "metadata.json"
    raw_path.write_bytes(data)
    effective_title = title or parsed.netloc + parsed.path[:80]
    metadata = {
        "id": source_id,
        "title": effective_title,
        "url": url,
        "project": project,
        "tags": tags or [],
        "created_at": utc_now(),
        "content_type": content_type,
        "raw_path": str(raw_path),
        "bytes": len(data),
        "truncated": truncated,
        "max_bytes": max_bytes,
    }
    meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8-sig", newline="\n")
    append_jsonl(paths.vault_source_registry, metadata)
    memory_id = store.add_memory(
        MemoryRecord(
            type="fact",
            project=project,
            text=f"Cevita fetched public learning source: {effective_title}. URL: {url}. File: {raw_path}",
            source="learning-vault-fetch-url",
            confidence=0.76,
            metadata=metadata,
        )
    )
    audit_id = store.write_audit(
        event="learning_vault.fetch_url",
        action="network.fetch",
        target=url,
        risk_level="L2",
        result="ok",
        reason="URL fetched into size-limited learning vault",
        evidence=[memory_id, str(raw_path), str(meta_path)],
    )
    return {"ok": True, "source_id": source_id, "raw_path": str(raw_path), "metadata_path": str(meta_path), "memory_id": memory_id, "audit_id": audit_id, "bytes": len(data), "truncated": truncated}


from __future__ import annotations

import json
import re
import sqlite3
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import (
    DEFAULT_BUSINESS_MAP,
    DEFAULT_KERNEL,
    DEFAULT_OPERATING_RULES,
    CevitaPaths,
)

REQUIRED_KERNEL_SNIPPETS = [
    "- Cevita owns a local learning vault: approved public resources, user corrections, task artifacts, software assets, quality-gate reports and self-check reports must be indexed locally before they become reusable capability.",
    "- Self-evolution/self-purification is a required product dimension, not marketing language: observe failures, capture corrections, promote repeated mistakes into hard rules/checkers, verify later outputs, and report whether the loop is assisted, semi-automatic, or fully automatic.",
    "- Cevita Life Kernel is the functional life-like operating layer: identity continuity, health score, emotion-state variables, survival-pressure metrics, learning debt, daily self-repair, quality-gate feedback and safety boundaries.",
    "- Company/customer/association/investor materials must use the relevant company VI, logo/template and brand palette before generation; files without the required VI are unfinished.",
    "- Chairman-facing files must not use italic text unless 主席 explicitly requests it in the current task.",
    "- Ordinary DOCX/WPS paragraphs default to 0 pt before/after spacing and single 1.0 line spacing unless an approved project template overrides it.",
    "- Chairman file/table rule: all files with tables or dense blocks, including Word/WPS, Excel/WPS, PPT, PDF, images, webpages and client materials, must allocate width and vertical space by content density and expected wrapped-line balance, never by lazy equal-width defaults.",
    "- Current-task consent is valid for low/medium-risk file, diagnostic, package-build and local execution work when 主席 has explicitly authorized the task in the active conversation; high-risk system changes still need OS-native confirmation or a dedicated owner session.",
]

REQUIRED_OPERATING_RULE_SNIPPETS = [
    "8. For learning work, use the local learning vault: plan, fetch or ingest, summarize, index, and audit before claiming Cevita learned it.",
    "9. Never perform uncontrolled background downloading. Learning must be logged, source-attributed, size-limited, and removable.",
    "10. For local tools such as CAD, FreeCAD, WPS, browsers and runtimes, query software asset memory before rediscovering from scratch.",
    "11. Before packaging or final delivery, test the current source tree explicitly rather than an older installed copy.",
    "12. Treat self-evolution as an executable closed loop: detect failure, store correction, promote rule, add/check a gate, verify the next result, and record evidence.",
    "13. Apply Chairman all-file layout rules before delivering any Word, Excel, PPT, PDF, image, webpage or customer material: use the required company VI, forbid italic text unless requested, keep approved compact spacing, use no default equal-width tables; short fields stay narrow; long fields receive space but never infinite width; row wrap counts should be balanced; if upper content is crowded and lower space is empty, move or resize content.",
    "14. Run the Cevita Life Kernel after substantial work or failures: update life_state.json, health score, emotion-like state, survival pressure, learning debt and next self-repair actions. Never claim real consciousness, suffering or biological fear.",
    "15. Cevita Resident may run at startup, but it must use privacy-safe metadata by default. It must not read or export passwords, banking, payments, private chats, browser content, screenshots, email bodies, WeChat content, or arbitrary files without explicit owner authorization.",
    "16. The memory tree / technology tree is local-first: roots are Cevita safety and capability layers; trunks are major projects; branches are work tasks; leaves are memories, files, corrections and delivery evidence.",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class MemoryRecord:
    type: str
    text: str
    project: str = "global"
    source: str = "manual"
    confidence: float = 0.8
    status: str = "active"
    id: str | None = None
    created_at: str | None = None
    metadata: dict[str, Any] | None = None


class CevitaStore:
    def __init__(self, paths: CevitaPaths):
        self.paths = paths

    def init(self) -> None:
        for path in [
            self.paths.home,
            self.paths.core,
            self.paths.projects,
            self.paths.memory,
            self.paths.db,
            self.paths.index,
            self.paths.permissions,
            self.paths.reports,
            self.paths.audit,
            self.paths.quality_reports,
            self.paths.system_diagnostics,
            self.paths.vault,
            self.paths.vault_sources,
            self.paths.vault_notes,
            self.paths.vault_plans,
            self.paths.vault_downloads,
            self.paths.vault_index,
        ]:
            path.mkdir(parents=True, exist_ok=True)

        self._write_if_missing(self.paths.global_kernel, DEFAULT_KERNEL)
        self._write_if_missing(self.paths.operating_rules, DEFAULT_OPERATING_RULES)
        self._write_if_missing(self.paths.business_map, DEFAULT_BUSINESS_MAP)
        self._ensure_contains(self.paths.global_kernel, REQUIRED_KERNEL_SNIPPETS)
        self._ensure_contains(self.paths.operating_rules, REQUIRED_OPERATING_RULE_SNIPPETS)

        for jsonl in [
            self.paths.lessons_jsonl,
            self.paths.corrections_jsonl,
            self.paths.facts_jsonl,
            self.paths.decisions_jsonl,
        ]:
            self._write_if_missing(jsonl, "")

        self._write_if_missing(
            self.paths.consent_store,
            json.dumps({"version": 1, "grants": []}, ensure_ascii=False, indent=2),
        )
        self._write_if_missing(
            self.paths.vault_manifest,
            json.dumps(
                {
                    "version": 1,
                    "product": "Cevita",
                    "public_name": "Cevita / 能力进化体",
                    "full_system_name": "Cevita Neuron Evolution System / 能力进化体神经元养成系统",
                    "purpose": "Local-first learning vault for sources, notes, plans, downloads, and reusable task knowledge.",
                    "policy": {
                        "uncontrolled_background_downloads": False,
                        "source_attribution_required": True,
                        "size_limited_fetch_required": True,
                        "cleanup_auditable": True,
                    },
                },
                ensure_ascii=False,
                indent=2,
            ),
        )
        self._write_if_missing(self.paths.vault_queue, "")
        self._write_if_missing(self.paths.vault_source_registry, "")
        self._write_if_missing(self.paths.software_assets, "[]")

        with self.connect() as conn:
            self._init_schema(conn)

    def connect(self) -> sqlite3.Connection:
        self.paths.db.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.paths.sqlite_path)
        conn.row_factory = sqlite3.Row
        return conn

    def add_memory(self, record: MemoryRecord) -> str:
        self.init()
        record_id = record.id or f"mem-{uuid.uuid4().hex[:12]}"
        created_at = record.created_at or utc_now()
        metadata = json.dumps(record.metadata or {}, ensure_ascii=False)

        with self.connect() as conn:
            conn.execute(
                """
                insert into memory
                    (id, type, project, text, source, confidence, status, created_at, updated_at, metadata_json)
                values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record_id,
                    record.type,
                    record.project,
                    record.text,
                    record.source,
                    record.confidence,
                    record.status,
                    created_at,
                    created_at,
                    metadata,
                ),
            )
            try:
                conn.execute(
                    "insert into memory_fts(rowid, id, type, project, text, source) values ((select rowid from memory where id = ?), ?, ?, ?, ?, ?)",
                    (record_id, record_id, record.type, record.project, record.text, record.source),
                )
            except sqlite3.OperationalError:
                pass
            conn.commit()

        target = {
            "lesson": self.paths.lessons_jsonl,
            "correction": self.paths.corrections_jsonl,
            "fact": self.paths.facts_jsonl,
            "decision": self.paths.decisions_jsonl,
        }.get(record.type, self.paths.memory / "memory.jsonl")
        self.append_jsonl(target, {**asdict(record), "id": record_id, "created_at": created_at})
        return record_id

    def search_memory(
        self,
        query: str,
        project: str | None = None,
        limit: int = 10,
        type_: str | None = None,
    ) -> list[dict[str, Any]]:
        self.init()
        normalized_query = query.strip()
        terms = [
            term
            for term in re.split(r"[\s,，。；;、/]+", normalized_query)
            if term
        ]
        like_terms = terms or [normalized_query]
        if normalized_query and normalized_query not in like_terms:
            like_terms.append(normalized_query)

        def fallback_like(conn: sqlite3.Connection, where: list[str], params: list[Any]) -> list[sqlite3.Row]:
            like_clause = " or ".join("text like ?" for _ in like_terms)
            sql = f"""
                select * from memory
                where {' and '.join(where)} and ({like_clause})
                order by updated_at desc
                limit ?
            """
            return conn.execute(sql, [*params, *(f"%{term}%" for term in like_terms), limit]).fetchall()

        with self.connect() as conn:
            params: list[Any] = []
            where = ["status = 'active'"]
            if project:
                where.append("(project = ? or project = 'global')")
                params.append(project)
            if type_:
                where.append("type = ?")
                params.append(type_)

            rows: list[sqlite3.Row]
            try:
                fts_query = normalized_query.replace('"', " ")
                sql = f"""
                    select memory.* from memory
                    join memory_fts on memory.rowid = memory_fts.rowid
                    where memory_fts match ? and {' and '.join('memory.' + w for w in where)}
                    order by memory.updated_at desc
                    limit ?
                """
                rows = conn.execute(sql, [fts_query, *params, limit]).fetchall()
                if not rows and like_terms:
                    rows = fallback_like(conn, where, params)
            except sqlite3.OperationalError:
                rows = fallback_like(conn, where, params)

        return [dict(row) for row in rows]

    def recent_memories(self, project: str | None = None, limit: int = 8) -> list[dict[str, Any]]:
        self.init()
        where = ["status = 'active'"]
        params: list[Any] = []
        if project:
            where.append("(project = ? or project = 'global')")
            params.append(project)
        with self.connect() as conn:
            rows = conn.execute(
                f"select * from memory where {' and '.join(where)} order by updated_at desc limit ?",
                [*params, limit],
            ).fetchall()
        return [dict(row) for row in rows]

    def add_edge(
        self,
        from_id: str,
        to_id: str,
        relation: str,
        source: str = "manual",
        confidence: float = 0.8,
    ) -> str:
        self.init()
        edge_id = f"edge-{uuid.uuid4().hex[:12]}"
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                insert into edges(id, from_id, to_id, relation, source, confidence, created_at)
                values (?, ?, ?, ?, ?, ?, ?)
                """,
                (edge_id, from_id, to_id, relation, source, confidence, now),
            )
            conn.commit()
        return edge_id

    def write_audit(
        self,
        event: str,
        action: str,
        target: str = "",
        risk_level: str = "L0",
        result: str = "ok",
        reason: str = "",
        evidence: list[str] | None = None,
    ) -> str:
        self.init()
        audit_id = f"audit-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
        now = utc_now()
        payload = {
            "audit_id": audit_id,
            "time": now,
            "event": event,
            "action": action,
            "target": target,
            "risk_level": risk_level,
            "result": result,
            "reason": reason,
            "evidence": evidence or [],
        }

        with self.connect() as conn:
            conn.execute(
                """
                insert into audit(id, event, action, target, risk_level, result, reason, evidence_json, created_at)
                values (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    audit_id,
                    event,
                    action,
                    target,
                    risk_level,
                    result,
                    reason,
                    json.dumps(evidence or [], ensure_ascii=False),
                    now,
                ),
            )
            conn.commit()
        self.append_jsonl(self.paths.audit / "audit.jsonl", payload)
        return audit_id

    @staticmethod
    def append_jsonl(path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")

    @staticmethod
    def _write_if_missing(path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text(text, encoding="utf-8", newline="\n")

    @staticmethod
    def _ensure_contains(path: Path, snippets: list[str]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
        additions = [snippet for snippet in snippets if snippet not in text]
        if additions:
            prefix = "\n" if text and not text.endswith("\n") else ""
            path.write_text(
                text + prefix + "\n".join(additions) + "\n",
                encoding="utf-8",
                newline="\n",
            )

    @staticmethod
    def _init_schema(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            create table if not exists memory (
                id text primary key,
                type text not null,
                project text not null,
                text text not null,
                source text not null,
                confidence real not null,
                status text not null,
                created_at text not null,
                updated_at text not null,
                metadata_json text not null default '{}'
            );

            create table if not exists edges (
                id text primary key,
                from_id text not null,
                to_id text not null,
                relation text not null,
                source text not null,
                confidence real not null,
                created_at text not null
            );

            create table if not exists audit (
                id text primary key,
                event text not null,
                action text not null,
                target text,
                risk_level text,
                result text,
                reason text,
                evidence_json text,
                created_at text not null
            );

            create table if not exists projects (
                id text primary key,
                name text not null,
                status text not null,
                goal text,
                updated_at text not null
            );
            """
        )
        try:
            conn.execute(
                "create virtual table if not exists memory_fts using fts5(id, type, project, text, source)"
            )
        except sqlite3.OperationalError:
            pass
        conn.commit()


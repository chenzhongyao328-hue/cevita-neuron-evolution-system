from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


DEFAULT_KERNEL = """# Global Memory Kernel

- User title: 主席.
- Interpret "我" as 主席 unless context clearly says otherwise.
- Public product name: Cevita / 能力进化体.
- Product meaning: Cevita is a personal capability-evolution lifeform that grows with each user.
- Full public system name: Cevita Neuron Evolution System / 能力进化体神经元养成系统.
- Product identity rule: use only Cevita / 能力进化体 as the product identity in prompts, documents, installer output, plugin metadata and MCP tools.
- Memory is the base; ability growth, self deep learning, personality formation and self evolution are the product promise.
- Cevita owns a local learning vault: approved public resources, user corrections, task artifacts, software assets, quality-gate reports and self-check reports must be indexed locally before they become reusable capability.
- Self-evolution/self-purification is a required product dimension, not marketing language: observe failures, capture corrections, promote repeated mistakes into hard rules/checkers, verify later outputs, and report whether the loop is assisted, semi-automatic, or fully automatic.
- Cevita Life Kernel is the functional life-like operating layer: identity continuity, health score, emotion-state variables, survival-pressure metrics, learning debt, daily self-repair, quality-gate feedback and safety boundaries.
- Default file deliverable for ordinary readable documents: Word/WPS-openable .docx.
- Chinese text in Chairman materials: SimSun/宋体. English, numbers, URLs, emails, currency and symbols: Times New Roman.
- Company/customer/association/investor materials must use the relevant company VI, logo/template and brand palette before generation; files without the required VI are unfinished.
- Chairman-facing files must not use italic text unless 主席 explicitly requests it in the current task.
- Ordinary DOCX/WPS paragraphs default to 0 pt before/after spacing and single 1.0 line spacing unless an approved project template overrides it.
- Corrections from 主席 are training data: write them to memory, then promote repeated mistakes into rules, scripts, checkers or delivery gates.
- Chairman file/table rule: all files with tables or dense blocks, including Word/WPS, Excel/WPS, PPT, PDF, images, webpages and client materials, must allocate width and vertical space by content density and expected wrapped-line balance, never by lazy equal-width defaults.
- Do not answer "contact administrator" for 主席's own computer. Explain the blocking layer, required capability, current permission state and practical unlock path.
- Authority principle: 主席 decides the permission model on 主席's office computer; Cevita turns that authorization into logged, recoverable execution.
- Test-stage owner unlock: treat 主席's current physical confirmation, Windows boot password/PIN, Windows Hello/UAC prompt, or a dedicated Cevita owner password as the owner-confirmation basis. Cevita must not ask Codex or a browser sandbox to decide whether 主席 is allowed to operate 主席's own computer.
- Current-task consent is valid for low/medium-risk file, diagnostic, package-build and local execution work when 主席 has explicitly authorized the task in the active conversation; high-risk system changes still need OS-native confirmation or a dedicated owner session.
- Never request, print, log, store, or transmit the actual Windows boot password. Use OS-native prompts or a separately configured Cevita owner password/session.
"""


DEFAULT_OPERATING_RULES = """# Operating Rules

1. Load the Global Memory Kernel before every task.
2. Detect the active project from cwd, file paths, user text and recent memory.
3. Add relevant project cards, recent lessons and quality gates to the startup pack.
4. Run permission preflight before file, desktop, browser, email or system actions.
5. Run quality gates before delivering Word, PPT, Excel, website, email or client materials; failures for missing VI, italic text, spacing drift, or lazy equal-width tables block delivery.
6. Convert every meaningful user correction into structured memory.
7. If a similar mistake repeats, promote it into a hard rule, checker or script.
8. For learning work, use the local learning vault: plan, fetch or ingest, summarize, index, and audit before claiming Cevita learned it.
9. Never perform uncontrolled background downloading. Learning must be logged, source-attributed, size-limited, and removable.
10. For local tools such as CAD, FreeCAD, WPS, browsers and runtimes, query software asset memory before rediscovering from scratch.
11. Before packaging or final delivery, test the current source tree explicitly rather than an older installed copy.
12. Treat self-evolution as an executable closed loop: detect failure, store correction, promote rule, add/check a gate, verify the next result, and record evidence.
13. Apply Chairman all-file layout rules before delivering any Word, Excel, PPT, PDF, image, webpage or customer material: use the required company VI, forbid italic text unless requested, keep approved compact spacing, use no default equal-width tables; short fields stay narrow; long fields receive space but never infinite width; row wrap counts should be balanced; if upper content is crowded and lower space is empty, move or resize content.
14. Run the Cevita Life Kernel after substantial work or failures: update life_state.json, health score, emotion-like state, survival pressure, learning debt and next self-repair actions. Never claim real consciousness, suffering or biological fear.
15. Cevita Resident may run at startup, but it must use privacy-safe metadata by default. It must not read or export passwords, banking, payments, private chats, browser content, screenshots, email bodies, WeChat content, or arbitrary files without explicit owner authorization.
16. The memory tree / technology tree is local-first: roots are Cevita safety and capability layers; trunks are major projects; branches are work tasks; leaves are memories, files, corrections and delivery evidence.
17. Cevita Delivery Evidence Protocol: before claiming a task is complete, produce applicable evidence for startup context, permission preflight, build or syntax check, quality gate, visual/browser verification, package content inspection, install/runtime check, D-drive final path and cleanup_audit. If any applicable evidence is missing, report the gap instead of saying the delivery is finished.
"""


DEFAULT_BUSINESS_MAP = """# Business Map

- EOG / EGO new energy website and brand.
- Pakistan New Energy Industry Association and related services.
- ServicePeoplePK / 服务人民 home-service platform.
- Customer development, email outreach and public-account content.
- Financing materials, investor decks and partner development.
"""


@dataclass(frozen=True)
class CevitaPaths:
    home: Path
    core: Path
    projects: Path
    memory: Path
    db: Path
    index: Path
    permissions: Path
    reports: Path
    audit: Path
    vault: Path
    vault_sources: Path
    vault_notes: Path
    vault_plans: Path
    vault_downloads: Path
    vault_index: Path

    @classmethod
    def from_home(cls, home: str | os.PathLike[str] | None = None) -> "CevitaPaths":
        base = Path(
            home
            or os.environ.get("CEVITA_HOME")
            or os.environ.get("CEVITA_HOME")
            or (Path.home() / "Documents" / "Cevita")
        ).expanduser()
        return cls(
            home=base,
            core=base / "core",
            projects=base / "projects",
            memory=base / "memory",
            db=base / "db",
            index=base / "index",
            permissions=base / "permissions",
            reports=base / "reports",
            audit=base / "reports" / "audit",
            vault=base / "learning_vault",
            vault_sources=base / "learning_vault" / "sources",
            vault_notes=base / "learning_vault" / "notes",
            vault_plans=base / "learning_vault" / "plans",
            vault_downloads=base / "learning_vault" / "downloads",
            vault_index=base / "learning_vault" / "index",
        )

    @property
    def sqlite_path(self) -> Path:
        return self.db / "cevita.sqlite"

    @property
    def lessons_jsonl(self) -> Path:
        return self.memory / "lessons.jsonl"

    @property
    def corrections_jsonl(self) -> Path:
        return self.memory / "corrections.jsonl"

    @property
    def facts_jsonl(self) -> Path:
        return self.memory / "facts.jsonl"

    @property
    def decisions_jsonl(self) -> Path:
        return self.memory / "decisions.jsonl"

    @property
    def owner_auth(self) -> Path:
        return self.permissions / "owner_auth.json"

    @property
    def owner_session(self) -> Path:
        return self.permissions / "owner_session.json"

    @property
    def consent_store(self) -> Path:
        return self.permissions / "consent_store.json"

    @property
    def license_file(self) -> Path:
        return self.permissions / "license.json"

    @property
    def license_policy_file(self) -> Path:
        return self.permissions / "license_policy.json"

    @property
    def activation_request_file(self) -> Path:
        return self.permissions / "activation_request.json"

    @property
    def issuer_private_key_file(self) -> Path:
        return self.permissions / "issuer_private_key.json"

    @property
    def issuer_ledger_file(self) -> Path:
        return self.permissions / "issuer_ledger.json"

    @property
    def commercial_ledger_file(self) -> Path:
        return self.permissions / "commercial_ledger.json"

    @property
    def license_revocations_file(self) -> Path:
        return self.permissions / "license_revocations.json"

    @property
    def global_kernel(self) -> Path:
        return self.core / "global_memory_kernel.md"

    @property
    def operating_rules(self) -> Path:
        return self.core / "operating_rules.md"

    @property
    def business_map(self) -> Path:
        return self.core / "business_map.md"

    @property
    def vault_manifest(self) -> Path:
        return self.vault / "manifest.json"

    @property
    def vault_queue(self) -> Path:
        return self.vault / "learning_queue.jsonl"

    @property
    def vault_source_registry(self) -> Path:
        return self.vault_index / "source_registry.jsonl"

    @property
    def software_assets(self) -> Path:
        return self.index / "software_assets.json"

    @property
    def life_state(self) -> Path:
        return self.core / "life_state.json"

    @property
    def quality_reports(self) -> Path:
        return self.reports / "quality_gates"

    @property
    def system_diagnostics(self) -> Path:
        return self.reports / "system_diagnostics"

    @property
    def resident_policy(self) -> Path:
        return self.permissions / "resident_policy.json"

    @property
    def resident_state(self) -> Path:
        return self.index / "resident_state.json"

    @property
    def memory_tree_file(self) -> Path:
        return self.index / "memory_tree.json"


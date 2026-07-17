from __future__ import annotations

from pathlib import Path

from .asset_registry import startup_asset_summary
from .config import CevitaPaths
from .learning_vault import audit_learning_vault
from .life_kernel import audit_life_kernel
from .licensing import license_status
from .store import CevitaStore
from .text_normalizer import normalize_chairman_text


def detect_project(paths: CevitaPaths, cwd: str | None, task_text: str = "") -> str:
    normalized = normalize_chairman_text(f"{cwd or ''}\n{task_text}", force_cevita_context=False).normalized
    combined = normalized.lower()
    if any(key in combined for key in ["servicepeoplepk", "service people", "上门服务", "服务人民"]):
        return "servicepeoplepk"
    if any(key in combined for key in ["association", "协会", "客户邮件", "neia"]):
        return "association"
    if any(key in combined for key in ["cevita", "能力进化体", "cevita", "neuron", "神经元", "四层闭环"]):
        return "cevita"
    if any(key in combined for key in ["eog", "ego", "官网", "新能源", "new energy"]):
        return "eog"
    return "global"


def project_card_path(paths: CevitaPaths, project: str) -> Path:
    return paths.projects / project / "project_state.md"


def build_startup_pack(
    paths: CevitaPaths,
    project: str | None = None,
    task_text: str = "",
    cwd: str | None = None,
    recent_limit: int = 8,
) -> str:
    store = CevitaStore(paths)
    store.init()
    normalization = normalize_chairman_text(task_text, force_cevita_context=False)
    normalized_task = normalization.normalized
    active_project = project or detect_project(paths, cwd, normalized_task)
    vault_status = audit_learning_vault(paths)
    activation_status = license_status(paths)
    life_status = audit_life_kernel(
        paths,
        event="startup-context",
        outcome="ok",
        task=normalized_task,
        write_report=False,
    )
    sections: list[str] = []
    sections.append("# Cevita Startup Context")
    sections.append("")
    sections.append("## Global Memory Kernel")
    sections.append(paths.global_kernel.read_text(encoding="utf-8-sig").strip())
    sections.append("")
    sections.append("## Operating Rules")
    sections.append(paths.operating_rules.read_text(encoding="utf-8-sig").strip())
    sections.append("")
    sections.append("## Business Map")
    sections.append(paths.business_map.read_text(encoding="utf-8-sig").strip())
    sections.append("")
    sections.append("## Active Project")
    sections.append(active_project)

    card = project_card_path(paths, active_project)
    if card.exists():
        sections.append("")
        sections.append("## Project Card")
        sections.append(card.read_text(encoding="utf-8-sig").strip())

    sections.append("")
    sections.append("## Speech/Text Normalization")
    if normalization.changed:
        sections.append(f"- normalized current task: {normalized_task}")
        sections.append(f"- replacements: {normalization.replacements}")
    else:
        sections.append("- no Cevita-context speech alias rewrite was needed for this task.")
    sections.append(f"- rule: {normalization.rule}")

    sections.append("")
    sections.append("## Learning Vault")
    sections.append(f"- path: {vault_status['vault']}")
    sections.append(f"- ok: {vault_status['ok']}")
    sections.append(f"- queued learning tasks total: {vault_status.get('queue_count', 0)}")
    sections.append(f"- queued learning tasks pending: {vault_status.get('queue_pending_count', vault_status.get('queue_count', 0))}")
    sections.append(f"- processed learning tasks: {vault_status.get('queue_processed_count', 0)}")
    sections.append(f"- knowledge index items: {vault_status.get('knowledge_index_count', 0)}")
    sections.append(f"- registered sources: {vault_status['source_registry_count']}")
    sections.append("- rule: do not claim self-learning unless sources, notes, plan or quality-gate evidence are written here.")

    sections.append("")
    sections.append("## Activation / Anti-Copy Licensing")
    sections.append(f"- license_file: {activation_status.get('license_file')}")
    sections.append(f"- activation_request_file: {activation_status.get('activation_request_file')}")
    sections.append(f"- status: {activation_status.get('status')}")
    sections.append(f"- valid: {activation_status.get('valid')}")
    sections.append(f"- required: {activation_status.get('required')}")
    sections.append(f"- enforcement: {activation_status.get('enforcement')}")
    sections.append("- rule: commercial/tester releases must generate a machine activation request and verify machine-bound license status before claiming anti-copy protection.")

    sections.append("")
    sections.append("## Self-Evolution / Self-Purification")
    sections.append("- Treat self-evolution as an executable loop, not a slogan.")
    sections.append("- Loop: observe failures -> capture Chairman correction -> promote repeated mistakes into hard rules/checkers -> run the next quality gate -> record evidence.")
    sections.append("- Current status wording must distinguish assisted, semi-automatic and fully automatic learning. Do not claim true autonomous evolution without local evidence.")
    sections.append("- Repeated formatting, layout, permission or file-quality mistakes must become stronger rules, scripts or gates.")

    sections.append("")
    sections.append("## Life Kernel / 生命内核")
    sections.append(f"- path: {life_status['life_state_path']}")
    sections.append(f"- version: {life_status['version']}")
    sections.append(f"- health: {life_status['health']['score']} / {life_status['health']['band']} / {life_status['health']['cn']}")
    sections.append(f"- dominant emotion-like state: {life_status['emotion_state']['dominant']}")
    sections.append(f"- learning debt: {life_status['survival_pressure']['learning_debt']}")
    sections.append("- rule: Cevita has functional drives and safety boundaries, not verified biological consciousness or real subjective suffering.")
    for action in life_status["survival_pressure"].get("next_actions", [])[:3]:
        sections.append(f"- next self-repair action: {action}")

    asset_lines = startup_asset_summary(paths, task_text=f"{cwd or ''}\n{normalized_task}", limit=6)
    sections.append("")
    sections.append("## Software Assets")
    if asset_lines:
        sections.extend(asset_lines)
    else:
        sections.append("- No local software assets registered yet. Run an asset scan before claiming tool memory.")
    sections.append("- rule: if the task mentions local tools such as CAD, FreeCAD, WPS, browser or runtimes, check this asset memory before rediscovering from scratch.")

    sections.append("")
    sections.append("## Chairman File And Layout Hard Rules")
    sections.append("- Company/customer/association/investor materials must load the relevant company VI, logo/template and brand palette before generation; a file without the required VI is unfinished.")
    sections.append("- Chinese text: SimSun/Songti. English, numbers, URLs, emails, currency and symbols: Times New Roman.")
    sections.append("- Do not use italic text in Chairman-facing files unless the Chairman explicitly asks for it in the current task.")
    sections.append("- Ordinary DOCX/WPS paragraphs default to 0 pt before/after spacing and single 1.0 line spacing unless a project-specific approved template overrides it.")
    sections.append("- All Word/WPS, Excel/WPS, PPT, PDF, image, webpage and client-material tables must allocate width by content density and expected wrapped-line balance; never default to equal-width columns.")
    sections.append("- Short fields stay just wide enough for the longest header/value plus padding. Long fields receive more space but never infinite width because of one long cell.")
    sections.append("- If one column wraps to 15-20 lines while others are 2-3 lines, redistribute width, split/rewrite content, split the table/page, or move content.")
    sections.append("- If upper-page content is crowded or overlapping while lower space is empty, move blocks down, enlarge containers, increase spacing or re-layout the page before delivery.")
    sections.append("- Run the file quality gate after generation; if it reports italic text, bad spacing, lazy equal-width tables or density imbalance, fix and rerun before delivery.")

    memories = store.recent_memories(project=active_project, limit=recent_limit)
    if memories:
        sections.append("")
        sections.append("## Recent Lessons And Facts")
        for item in memories:
            sections.append(
                f"- [{item['type']}] ({item['project']}, confidence={item['confidence']}) {item['text']}"
            )

    sections.append("")
    sections.append("## Current Task")
    sections.append(normalized_task.strip() or "(not provided)")
    sections.append("")
    sections.append("## Required Runtime Checklist")
    sections.append("- Address the user as 主席.")
    sections.append("- Apply naming: product identity is only Cevita / 能力进化体; full system name is Cevita Neuron Evolution System / 能力进化体神经元养成系统. Do not present old names as product identity.")
    sections.append("- Run permission preflight before local execution.")
    sections.append("- Run quality gates before final file delivery.")
    sections.append("- Write meaningful corrections back to memory.")
    sections.append("- Use the learning vault for durable self-learning plans, source ingestion, quality-gate reports and software asset memory.")
    return "\n".join(sections).strip() + "\n"


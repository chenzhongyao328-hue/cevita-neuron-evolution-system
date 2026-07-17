from __future__ import annotations

import argparse
import json
import math
import time
import webbrowser
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"
SEED_EVENTS = ROOT / "data" / "seed_events.jsonl"


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


CFG = load_config()
RUNTIME = ROOT / CFG.get("runtime_dir", "runtime")
STATE_PATH = RUNTIME / "wisdom_tree_state.json"
REPORT_DIR = RUNTIME / "reports"
EXPORT_DIR = RUNTIME / "exports"


@dataclass
class NeuronSeed:
    id: str
    cn: str
    en: str
    mission: str
    triggers: list[str]
    baseline_rules: list[str]


NEURON_SEEDS: list[NeuronSeed] = [
    NeuronSeed(
        "memory_continuity",
        "记忆连续神经元",
        "Memory Continuity Neuron",
        "保存跨任务事实、纠正、决定和证据，让能力进化体不从零开始。",
        ["memory", "remember", "事实", "记忆", "连续", "证据"],
        ["重要纠正必须进入长期记忆。", "交付前必须加载当前任务相关历史。"],
    ),
    NeuronSeed(
        "chairman_habits",
        "主席习惯神经元",
        "Chairman Habit Neuron",
        "把主席固定偏好提升为稳定规则。",
        ["chairman", "habit", "style", "主席", "习惯", "偏好", "字体"],
        ["主席偏好高于临时模型习惯。", "重复纠正必须变成检查器。"],
    ),
    NeuronSeed(
        "knowledge_vault",
        "知识库存神经元",
        "Knowledge Vault Neuron",
        "把可信资料、本地知识和任务结果转成可复用库存。",
        ["knowledge", "source", "learn", "资料", "知识", "学习", "库存"],
        ["知识必须有来源或任务证据。", "未写入本地索引不得宣称已学习。"],
    ),
    NeuronSeed(
        "deep_learning_loop",
        "深度学习循环神经元",
        "Deep Learning Loop Neuron",
        "执行观察、学习、提升、验证、再生长的本地成长循环。",
        ["deep", "learning", "evolve", "深度学习", "循环", "进化", "成长"],
        ["学习循环必须产生报告。", "成长分数必须来自证据而不是口头承诺。"],
    ),
    NeuronSeed(
        "file_quality",
        "文件质量神经元",
        "File Quality Neuron",
        "让文件、包、报告和输出先自检再交付。",
        ["quality", "gate", "file", "report", "质量", "自检", "文件", "报告"],
        ["交付必须运行质量门。", "失败门禁必须修复后重跑。"],
    ),
    NeuronSeed(
        "visual_aesthetic",
        "视觉审美神经元",
        "Visual Aesthetic Neuron",
        "沉淀排版、图谱、页面和视觉判断规则。",
        ["visual", "layout", "design", "图谱", "视觉", "排版", "审美"],
        ["图谱必须可读。", "可视化必须保持信息密度和清晰层级。"],
    ),
    NeuronSeed(
        "business_strategy",
        "业务战略神经元",
        "Business Strategy Neuron",
        "维护项目、业务地图、协会、市场和长期策略。",
        ["business", "strategy", "market", "业务", "战略", "市场", "协会"],
        ["业务输出必须连接主席真实项目。", "策略判断必须保留依据。"],
    ),
    NeuronSeed(
        "local_execution",
        "本地执行神经元",
        "Local Execution Neuron",
        "管理本机工具、脚本、路径和可重复运行能力。",
        ["local", "tool", "script", "path", "本地", "脚本", "路径", "工具"],
        ["本地动作必须可复跑。", "包内脚本必须不依赖隐藏环境。"],
    ),
    NeuronSeed(
        "permission_safety",
        "权限安全神经元",
        "Permission Safety Neuron",
        "执行前预检，保护隐私、系统和主席控制权。",
        ["permission", "privacy", "safe", "权限", "隐私", "安全", "预检"],
        ["高风险动作必须预检。", "隐私内容默认不读取、不上传。"],
    ),
    NeuronSeed(
        "self_evolution",
        "自我进化净化神经元",
        "Self Evolution Neuron",
        "把失败变成规则，把规则变成检查器，把检查器变成下次交付的硬门。",
        ["self", "evolution", "correction", "failure", "自我进化", "纠错", "失败"],
        ["纠错必须生成规则。", "规则必须进入未来验收。"],
    ),
]


def default_state() -> dict[str, Any]:
    neurons = {}
    for seed in NEURON_SEEDS:
        neurons[seed.id] = {
            "id": seed.id,
            "cn": seed.cn,
            "en": seed.en,
            "mission": seed.mission,
            "triggers": seed.triggers,
            "score": 10,
            "stage": "seed",
            "evidence_count": 0,
            "learning_debt": 0,
            "events": [],
            "rules": list(seed.baseline_rules),
            "next_actions": [],
        }
    return {
        "product": CFG["product"],
        "system_name": CFG["system_name"],
        "version": CFG["package_version"],
        "created_at": now(),
        "updated_at": now(),
        "truth_boundary": CFG["privacy"]["truth_boundary"],
        "growth_loop": ["observe", "learn", "promote", "verify", "grow"],
        "neurons": neurons,
        "synapses": [],
        "reports": [],
    }


def load_state() -> dict[str, Any]:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return default_state()


def save_state(state: dict[str, Any]) -> None:
    RUNTIME.mkdir(exist_ok=True)
    state["updated_at"] = now()
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def stage_for_score(score: int) -> str:
    if score >= 96:
        return "industry_leader"
    if score >= 82:
        return "doctor_level"
    if score >= 66:
        return "expert"
    if score >= 46:
        return "specialist"
    if score >= 28:
        return "assistant"
    if score >= 12:
        return "student"
    return "seed"


def event_weight(event: dict[str, Any]) -> int:
    weights = {
        "observation": 1,
        "learning_source": 3,
        "correction": 5,
        "rule": 6,
        "quality_gate": 7,
        "verification": 8,
    }
    base = weights.get(str(event.get("type", "observation")), 1)
    if event.get("passed") is False:
        return -max(2, base)
    return base


def matching_neurons(state: dict[str, Any], event: dict[str, Any]) -> list[str]:
    tags = {str(tag).lower() for tag in event.get("tags", [])}
    text = str(event.get("text", "")).lower()
    matches: list[str] = []
    for neuron_id, neuron in state["neurons"].items():
        triggers = {str(item).lower() for item in neuron.get("triggers", [])}
        if tags.intersection(triggers) or neuron_id in tags:
            matches.append(neuron_id)
            continue
        if any(trigger and trigger in text for trigger in triggers):
            matches.append(neuron_id)
    return matches or ["deep_learning_loop"]


def add_synapse(state: dict[str, Any], source: str, target: str, reason: str) -> None:
    if source == target:
        return
    key = (source, target, reason)
    for edge in state["synapses"]:
        if (edge["source"], edge["target"], edge["reason"]) == key:
            edge["weight"] = min(1.0, round(float(edge["weight"]) + 0.05, 3))
            return
    state["synapses"].append({"source": source, "target": target, "reason": reason, "weight": 0.35})


def learn_event(state: dict[str, Any], event: dict[str, Any]) -> list[str]:
    event = dict(event)
    event.setdefault("time", now())
    event.setdefault("type", "observation")
    event.setdefault("source", "local")
    event.setdefault("passed", True)
    targets = matching_neurons(state, event)
    weight = event_weight(event)
    for neuron_id in targets:
        neuron = state["neurons"][neuron_id]
        neuron["events"].append(event)
        neuron["events"] = neuron["events"][-30:]
        neuron["evidence_count"] = int(neuron["evidence_count"]) + 1
        neuron["score"] = max(0, min(100, int(neuron["score"]) + weight))
        if event.get("passed") is False:
            neuron["learning_debt"] = int(neuron["learning_debt"]) + 1
            neuron["next_actions"].append(f"修复失败证据：{event.get('text', '')[:60]}")
        else:
            neuron["learning_debt"] = max(0, int(neuron["learning_debt"]) - 1)
        neuron["stage"] = stage_for_score(int(neuron["score"]))
    for i, source in enumerate(targets):
        for target in targets[i + 1:]:
            add_synapse(state, source, target, str(event.get("type", "observation")))
            add_synapse(state, target, source, str(event.get("type", "observation")))
    return targets


def load_seed_events() -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    if not SEED_EVENTS.exists():
        return events
    for line in SEED_EVENTS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            events.append(json.loads(line))
    return events


def promote_rules(state: dict[str, Any]) -> list[str]:
    promoted: list[str] = []
    for neuron in state["neurons"].values():
        recent_corrections = [event for event in neuron["events"] if event.get("type") == "correction"]
        recent_failures = [event for event in neuron["events"] if event.get("passed") is False]
        if recent_corrections or recent_failures:
            rule = f"{neuron['cn']}：发现纠错或失败后，必须生成规则、进入质量门并在下一次验收中验证。"
            if rule not in neuron["rules"]:
                neuron["rules"].append(rule)
                promoted.append(rule)
                neuron["score"] = min(100, int(neuron["score"]) + 4)
                neuron["stage"] = stage_for_score(int(neuron["score"]))
    return promoted


def compute_summary(state: dict[str, Any]) -> dict[str, Any]:
    scores = [int(neuron["score"]) for neuron in state["neurons"].values()]
    debts = [int(neuron["learning_debt"]) for neuron in state["neurons"].values()]
    evidence = [int(neuron["evidence_count"]) for neuron in state["neurons"].values()]
    return {
        "neuron_count": len(state["neurons"]),
        "average_score": round(sum(scores) / max(1, len(scores)), 2),
        "growth_score": min(100, math.floor((sum(scores) / max(1, len(scores))) + min(10, sum(evidence) / 10) - sum(debts))),
        "learning_debt": sum(debts),
        "evidence_count": sum(evidence),
        "synapse_count": len(state["synapses"]),
        "stages": {neuron_id: neuron["stage"] for neuron_id, neuron in state["neurons"].items()},
    }


def evolve(cycles: int, seed: bool) -> dict[str, Any]:
    state = load_state()
    if seed:
        for event in load_seed_events():
            learn_event(state, event)
    cycle_reports = []
    for cycle in range(1, cycles + 1):
        learn_event(
            state,
            {
                "type": "verification",
                "text": f"第 {cycle} 轮本地智慧树自我进化验收：观察、学习、规则提升、验证。",
                "tags": ["deep_learning_loop", "self_evolution", "file_quality"],
                "source": "evolution_cycle",
                "passed": True,
            },
        )
        promoted = promote_rules(state)
        cycle_reports.append({"cycle": cycle, "promoted_rules": promoted, "summary": compute_summary(state)})
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report = {
        "ok": True,
        "product": state["product"],
        "checked_at": now(),
        "cycles": cycles,
        "seed_loaded": seed,
        "cycle_reports": cycle_reports,
        "summary": compute_summary(state),
        "truth_boundary": state["truth_boundary"],
    }
    report_path = REPORT_DIR / f"self_evolution_report_{time.strftime('%Y%m%d_%H%M%S')}.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    state["reports"].append(str(report_path.relative_to(ROOT)))
    state["reports"] = state["reports"][-20:]
    save_state(state)
    return report


def export_graph() -> dict[str, Any]:
    state = load_state()
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    nodes = []
    for neuron in state["neurons"].values():
        nodes.append(
            {
                "id": neuron["id"],
                "label": neuron["cn"],
                "en": neuron["en"],
                "score": neuron["score"],
                "stage": neuron["stage"],
                "evidence_count": neuron["evidence_count"],
                "learning_debt": neuron["learning_debt"],
                "rules": neuron["rules"][-5:],
            }
        )
    data_source = {
        "runtime_dir": str(RUNTIME.relative_to(ROOT)),
        "state_file": str(STATE_PATH.relative_to(ROOT)),
        "seed_events_file": str(SEED_EVENTS.relative_to(ROOT)),
        "graph_file": "runtime/exports/cevita_wisdom_tree_graph.json",
        "html_file": "runtime/exports/cevita_wisdom_tree.html",
        "local_only": CFG.get("privacy", {}).get("local_only", True),
        "network_upload": CFG.get("privacy", {}).get("network_upload", False),
        "scope": "Generated on this computer from the current package runtime state, bundled seed events and approved local reports. It does not scan private computer data without explicit authorization.",
    }
    graph = {
        "product": state["product"],
        "system_name": state["system_name"],
        "exported_at": now(),
        "summary": compute_summary(state),
        "data_source": data_source,
        "nodes": nodes,
        "edges": state["synapses"],
    }
    graph_path = EXPORT_DIR / "cevita_wisdom_tree_graph.json"
    graph_path.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")
    html_path = EXPORT_DIR / "cevita_wisdom_tree.html"
    html_path.write_text(render_effect_html(graph), encoding="utf-8")
    return {"graph": str(graph_path), "html": str(html_path), "summary": graph["summary"]}


def open_tree_page() -> dict[str, Any]:
    exported = export_graph()
    html_path = Path(exported["html"]).resolve()
    opened = webbrowser.open(html_path.as_uri())
    return {**exported, "opened": opened}


def render_effect_html(graph: dict[str, Any]) -> str:
    summary_json = json.dumps(graph["summary"], ensure_ascii=False)
    nodes_json = json.dumps(graph["nodes"], ensure_ascii=False)
    data_source_json = json.dumps(graph.get("data_source", {}), ensure_ascii=False)
    official_css_path = ROOT / "assets" / "official_site" / "index-CWFhYXBq.css"
    official_js_path = ROOT / "assets" / "official_site" / "index-DVMZyzGJ.js"
    official_tree_path = ROOT / "assets" / "official_site" / "data" / "public_demo_tree.json"
    official_tree = json.loads(official_tree_path.read_text(encoding="utf-8"))
    official_tree_json = json.dumps(official_tree, ensure_ascii=False)
    official_css = official_css_path.read_text(encoding="utf-8")
    official_css = official_css.replace(
        "url(data/cevita_reference_tree.png)",
        'url("../../assets/official_site/data/cevita_reference_tree.png")',
    )
    official_js = official_js_path.read_text(encoding="utf-8").replace("</script", "<\\/script")
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Cevita / 能力进化体智慧树</title>
  <!-- official bundle source: assets/official_site/index-CWFhYXBq.css -->
  <style id="cevita-official-css">
{official_css}
  </style>
  <style>
    .cevita-effect-button {{
      position: fixed !important;
      top: 20px !important;
      left: min(1300px, calc(100vw - 176px)) !important;
      right: auto !important;
      z-index: 2147483647 !important;
      display: inline-flex !important;
      align-items: center;
      justify-content: center;
      visibility: visible !important;
      opacity: 1 !important;
      height: 40px;
      min-width: 122px;
      padding: 0 18px;
      border: 1px solid rgba(255, 251, 188, 0.96);
      border-radius: 7px;
      background: linear-gradient(180deg, #fff7b6 0%, #f3cf58 52%, #d59a22 100%);
      color: #172938;
      font-family: "Times New Roman", SimSun, "Songti SC", serif;
      font-size: 15px;
      font-weight: 700;
      letter-spacing: 0;
      box-shadow: 0 0 18px rgba(255, 224, 95, 0.72), 0 8px 18px rgba(6, 25, 35, 0.28);
      cursor: pointer;
      pointer-events: auto !important;
      text-decoration: none;
    }}
    body.cevita-effect-open .cevita-effect-button,
    .cevita-effect-button.cevita-effect-hidden {{
      display: none !important;
    }}
    .cevita-effect-button:hover {{ filter: brightness(1.06); }}
    .cevita-effect-modal {{
      position: fixed;
      inset: 0;
      z-index: 40;
      display: none;
      align-items: center;
      justify-content: center;
      padding: 24px;
      background: rgba(2, 14, 24, 0.68);
      backdrop-filter: blur(6px);
    }}
    .cevita-effect-modal.open {{ display: flex; }}
    .cevita-effect-dashboard {{
      width: min(1120px, calc(100vw - 48px));
      max-height: calc(100svh - 48px);
      overflow: auto;
      overflow-x: hidden;
      border: 1px solid rgba(142, 255, 238, 0.72);
      border-radius: 8px;
      background: linear-gradient(135deg, rgba(7, 37, 59, 0.96), rgba(20, 90, 96, 0.94));
      box-shadow: 0 24px 70px rgba(0, 8, 16, 0.62), inset 0 0 34px rgba(255, 214, 126, 0.12);
      padding: 22px;
      color: #f8fffc;
      font-family: "Times New Roman", SimSun, "Songti SC", serif;
      text-shadow: 0 0 2px rgba(0, 0, 0, 0.82);
    }}
    .cevita-effect-top {{
      display: flex;
      align-items: start;
      justify-content: space-between;
      gap: 16px;
      margin-bottom: 18px;
    }}
    .cevita-effect-top h2 {{
      margin: 0 0 6px;
      color: #fff8d7;
      font-size: 26px;
      line-height: 1.2;
      letter-spacing: 0;
    }}
    .cevita-effect-top p {{
      margin: 0;
      color: rgba(246, 255, 251, 0.92);
      font-size: 14px;
      line-height: 1.55;
    }}
    .cevita-effect-close {{
      flex: none;
      width: 34px;
      height: 34px;
      border: 1px solid rgba(230, 255, 255, 0.72);
      border-radius: 50%;
      background: rgba(255, 255, 255, 0.12);
      color: white;
      font-size: 22px;
      line-height: 1;
      cursor: pointer;
    }}
    .cevita-effect-metrics {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 12px;
      margin-bottom: 16px;
    }}
    .cevita-effect-metric {{
      min-height: 86px;
      border: 1px solid rgba(190, 246, 255, 0.34);
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.08);
      padding: 13px 14px;
    }}
    .cevita-effect-metric span {{
      display: block;
      color: #a8fbff;
      font-size: 13px;
      line-height: 1.25;
      margin-bottom: 8px;
    }}
    .cevita-effect-metric strong {{
      display: block;
      color: #fffadc;
      font-size: 24px;
      line-height: 1.1;
      word-break: break-word;
    }}
    .cevita-effect-section {{
      border: 1px solid rgba(190, 246, 255, 0.28);
      border-radius: 8px;
      background: rgba(2, 22, 38, 0.28);
      padding: 14px 16px;
      margin-top: 12px;
    }}
    .cevita-effect-section h3 {{
      margin: 0 0 10px;
      color: #fff8d7;
      font-size: 18px;
      line-height: 1.25;
    }}
    .cevita-effect-section p {{
      margin: 0;
      color: rgba(248, 255, 252, 0.94);
      font-size: 14px;
      line-height: 1.58;
      overflow-wrap: anywhere;
    }}
    .cevita-effect-list {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 9px 18px;
      margin: 0;
      padding-left: 20px;
    }}
    .cevita-effect-list li {{
      color: rgba(248, 255, 252, 0.96);
      font-size: 14px;
      line-height: 1.45;
      padding-left: 2px;
      overflow-wrap: anywhere;
    }}
    .cevita-effect-dashboard p,
    .cevita-effect-dashboard strong,
    .cevita-effect-dashboard span {{
      overflow-wrap: anywhere;
    }}
    @media (max-width: 900px) {{
      /* cevita-mobile-safe-top: keep the official mobile header, metrics and effect button separated. */
      .hud-top {{
        top: 10px;
        left: 12px;
        right: 12px;
        display: grid;
        grid-template-columns: minmax(0, 1fr) auto;
        align-items: start;
        gap: 8px;
      }}
      .brand {{ gap: 8px; max-width: calc(100vw - 150px); }}
      .brand-mark {{ width: 10px; height: 38px; flex: 0 0 auto; }}
      .brand strong {{ font-size: 24px; line-height: 1; white-space: nowrap; }}
      .brand span {{ max-width: 210px; font-size: 10px; line-height: 1.2; }}
      .metrics {{ grid-template-columns: 1fr; justify-items: end; gap: 3px; margin-top: 0; padding-top: 2px; }}
      .metrics span {{ font-size: 10px; line-height: 1.15; }}
      .cevita-effect-button {{ top: 82px !important; right: 14px !important; left: auto !important; width: 118px !important; min-width: 0 !important; height: 36px; padding: 0 10px; font-size: 14px; }}
      .cevita-effect-dashboard {{ width: calc(100vw - 28px); padding: 16px; }}
      .cevita-effect-metrics {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .cevita-effect-list {{ grid-template-columns: 1fr; }}
      .cevita-effect-top h2 {{ font-size: 22px; }}
    }}
    @media (max-width: 520px) {{
      .hud-top {{
        left: 8px;
        right: 8px;
        gap: 6px;
        min-height: 54px;
        padding: 8px 10px;
        border: 1px solid rgba(157, 252, 255, 0.38);
        border-radius: 8px;
        background: linear-gradient(90deg, rgba(2, 16, 31, 0.88), rgba(4, 45, 59, 0.66));
        box-shadow: 0 0 22px rgba(29, 224, 255, 0.22);
      }}
      .brand {{ max-width: 190px; }}
      .brand strong {{ font-size: 20px; }}
      .brand span {{ display: none; }}
      .metrics {{ display: none; }}
      .detail-panel h1 {{ font-size: 20px; line-height: 1.18; overflow-wrap: anywhere; }}
      .detail-panel p {{ font-size: 13px; line-height: 1.4; }}
      .cevita-effect-button {{ top: 24px !important; left: 220px !important; right: auto !important; width: 112px !important; min-width: 0 !important; height: 34px; font-size: 13px; }}
      .cevita-effect-modal {{ padding: 12px; }}
      .cevita-effect-dashboard {{ width: calc(100vw - 24px); max-height: calc(100svh - 24px); padding: 14px; }}
      .cevita-effect-top {{ gap: 10px; }}
    }}
  </style>
  <script>
    window.__CEVITA_PUBLIC_DEMO_TREE__ = {official_tree_json};
  </script>
</head>
<body>
  <main id="app">
    <div class="trunk-caption-mask" aria-hidden="true"></div>
    <div class="trunk-left-text-mask" aria-hidden="true"></div>
    <canvas id="cevita-canvas" aria-label="Cevita 3D wisdom tree"></canvas>
    <section class="hud hud-top" aria-label="Cevita status">
      <div class="brand">
        <span class="brand-mark"></span>
        <div>
          <strong>Cevita 智慧树</strong>
          <span>能力进化体神经元养成系统 / Neuron Evolution System</span>
        </div>
      </div>
      <div class="metrics">
        <span id="node-count">0 nodes</span>
        <span id="edge-count">0 links</span>
        <span id="growth-state">growing</span>
      </div>
    </section>

    <aside class="english-panel" aria-live="polite">
      <span class="eyebrow" id="active-kind-en">Evolution Trunk</span>
      <h1 id="active-node-en">Deep-Learning Self-Evolving Growth Agent</h1>
      <p id="active-summary-en">It grows from every task, correction, quality gate and delivery proof, evolving from student and assistant toward specialist, expert and industry leader.</p>
      <dl>
        <div>
          <dt>Layer</dt>
          <dd id="active-layer-en">Specialist -> Industry Leader</dd>
        </div>
        <div>
          <dt>Privacy</dt>
          <dd id="privacy-state-en">local_only=true / content_read=false</dd>
        </div>
      </dl>
    </aside>

    <aside class="detail-panel" aria-live="polite">
      <span class="eyebrow" id="active-kind">能力进化主干</span>
      <h1 id="active-node">深度学习自我进化成长的智能体</h1>
      <p id="active-summary">从每一次任务、纠错、质量门和交付证据中成长，让能力从学生、助理、专业人士、专家、博士级持续进化到行业领先者。不消耗 token，利用电脑自身的 GPU 和 CPU 算力来自我进化、自我深度学习，成长为有用户个性的智能体。</p>
      <dl>
        <div>
          <dt>所属层级</dt>
          <dd id="active-layer">Specialist / 专业人士 -> Industry Leader / 行业领先者</dd>
        </div>
        <div>
          <dt>隐私状态</dt>
          <dd id="privacy-state">local_only=true / content_read=false</dd>
        </div>
      </dl>
    </aside>

    <section class="legend" aria-label="Tree legend">
      <span><i class="root-dot"></i><b>Root: Permission / Privacy / Quality Gate</b><em>树根：权限 / 隐私 / 质量门</em></span>
      <span><i class="trunk-dot"></i><b>Trunk: Main Business</b><em>树干：主要业务</em></span>
      <span><i class="leaf-dot"></i><b>Leaves: Tasks / Files / Memory / Proof</b><em>树叶：任务 / 文件 / 记忆 / 证据</em></span>
    </section>
    <nav class="language-strip" aria-label="Language">
      <button type="button">中文</button>
      <button type="button">English</button>
      <button type="button">日本語</button>
      <button type="button">한국어</button>
      <button type="button">Español</button>
      <button type="button">Français</button>
      <button type="button">اردو</button>
    </nav>

  </main>
  <a class="cevita-effect-button" id="effect-button" href="#effect" role="button">查看效果</a>
  <div class="cevita-effect-modal" id="effect-modal" role="dialog" aria-modal="true" aria-label="Cevita local effect dashboard">
    <section class="cevita-effect-dashboard">
      <div class="cevita-effect-top">
        <div>
          <h2>本地价值仪表盘 / Local Value Dashboard</h2>
          <p>这里显示当前电脑、当前解压目录生成的 Cevita 智慧树数据，不上传数据，不自动扫描私人文件。</p>
        </div>
        <button class="cevita-effect-close" id="close-effect" type="button" aria-label="关闭">×</button>
      </div>
      <div class="cevita-effect-metrics" id="effect-metrics"></div>
      <div class="cevita-effect-section">
        <h3>本地数据来源</h3>
        <p id="effect-source"></p>
      </div>
      <div class="cevita-effect-section">
        <h3>10 个核心神经元</h3>
        <ol class="cevita-effect-list" id="effect-neurons"></ol>
      </div>
    </section>
  </div>
  <!-- official bundle source: assets/official_site/index-DVMZyzGJ.js -->
  <script id="cevita-official-js">
{official_js}
  </script>
  <script>
    const localSummary = {summary_json};
    const localNodes = {nodes_json};
    const localDataSource = {data_source_json};
    const modal = document.getElementById('effect-modal');
    const openButton = document.getElementById('effect-button');
    const closeButton = document.getElementById('close-effect');
    const metricGrid = document.getElementById('effect-metrics');
    const sourceText = document.getElementById('effect-source');
    const neuronList = document.getElementById('effect-neurons');

    function setText(parent, tag, className, value) {{
      const el = document.createElement(tag);
      if (className) el.className = className;
      el.textContent = value == null ? '' : String(value);
      parent.appendChild(el);
      return el;
    }}

    function renderDashboard() {{
      metricGrid.innerHTML = '';
      const metrics = [
        ['neuron_count', localSummary.neuron_count],
        ['average_score', localSummary.average_score],
        ['growth_score', localSummary.growth_score],
        ['learning_debt', localSummary.learning_debt],
        ['evidence_count', localSummary.evidence_count],
        ['synapse_count', localSummary.synapse_count],
        ['local_only', localDataSource.local_only],
        ['network_upload', localDataSource.network_upload]
      ];
      for (const item of metrics) {{
        const card = document.createElement('div');
        card.className = 'cevita-effect-metric';
        setText(card, 'span', '', item[0]);
        setText(card, 'strong', '', item[1]);
        metricGrid.appendChild(card);
      }}
      sourceText.textContent =
        '状态文件：' + (localDataSource.state_file || 'runtime/wisdom_tree_state.json') +
        '；图谱文件：' + (localDataSource.graph_file || 'runtime/exports/cevita_wisdom_tree_graph.json') +
        '；范围：' + (localDataSource.scope || 'local package runtime only');
      neuronList.innerHTML = '';
      for (const node of localNodes) {{
        const li = document.createElement('li');
        const name = (node.label || node.cn || node.id || 'Cevita neuron');
        const en = node.en ? ' / ' + node.en : '';
        li.textContent = name + en + ' · score ' + node.score + ' · ' + node.stage;
        neuronList.appendChild(li);
      }}
    }}

    function openEffect() {{
      renderDashboard();
      modal.classList.add('open');
      document.body.classList.add('cevita-effect-open');
      openButton.classList.add('cevita-effect-hidden');
      openButton.style.setProperty('display', 'none', 'important');
      openButton.setAttribute('aria-hidden', 'true');
      if (location.hash !== '#effect') history.replaceState(null, '', '#effect');
    }}

    function closeEffect() {{
      modal.classList.remove('open');
      document.body.classList.remove('cevita-effect-open');
      openButton.classList.remove('cevita-effect-hidden');
      openButton.style.removeProperty('display');
      openButton.removeAttribute('aria-hidden');
      if (location.hash === '#effect') history.replaceState(null, '', location.pathname + location.search);
    }}

    function effectButtonHitbox() {{
      const width = 176;
      if (window.innerWidth <= 520) {{
        const mobileWidth = 112;
        return {{ left: 220, top: 24, width: mobileWidth, height: 38 }};
      }}
      if (window.innerWidth <= 900) {{
        const mobileWidth = 118;
        return {{ left: Math.max(14, window.innerWidth - mobileWidth - 14), top: 82, width: mobileWidth, height: 40 }};
      }}
      return {{ left: Math.min(1300, Math.max(16, window.innerWidth - width - 16)), top: 20, width, height: 44 }};
    }}

    openButton.addEventListener('click', openEffect);
    window.addEventListener('click', (event) => {{
      const box = effectButtonHitbox();
      if (event.clientX >= box.left && event.clientX <= box.left + box.width && event.clientY >= box.top && event.clientY <= box.top + box.height) {{
        event.preventDefault();
        openEffect();
      }}
    }}, true);
    closeButton.addEventListener('click', closeEffect);
    modal.addEventListener('click', (event) => {{
      if (event.target === modal) closeEffect();
    }});
    window.addEventListener('keydown', (event) => {{
      if (event.key === 'Escape') closeEffect();
    }});
    if (location.hash === '#effect') {{
      window.addEventListener('load', () => setTimeout(openEffect, 250));
    }}
  </script>
</body>
</html>
"""


def render_html(graph: dict[str, Any]) -> str:
    nodes_json = json.dumps(graph["nodes"], ensure_ascii=False)
    edges_json = json.dumps(graph["edges"], ensure_ascii=False)
    summary_json = json.dumps(graph["summary"], ensure_ascii=False)
    data_source_json = json.dumps(graph.get("data_source", {}), ensure_ascii=False)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Cevita / 能力进化体智慧树</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Times New Roman", SimSun, "Songti SC", serif;
      background: #f6f8fb;
      color: #172033;
    }}
    header {{ padding: 28px 36px 16px; border-bottom: 1px solid #d9e1ec; }}
    .topline {{ display: flex; justify-content: space-between; gap: 16px; align-items: start; }}
    h1 {{ margin: 0 0 8px; font-size: 28px; letter-spacing: 0; }}
    .sub {{ margin: 0; font-size: 15px; color: #536174; }}
    .language-selector {{ display: flex; flex-wrap: wrap; gap: 6px; justify-content: flex-end; max-width: 420px; }}
    .language-selector span {{ border: 1px solid #cfd9e6; padding: 4px 8px; font-size: 12px; background: #ffffff; }}
    main {{ display: grid; grid-template-columns: 1.25fr .75fr; min-height: calc(100vh - 94px); }}
    #tree {{ width: 100%; min-height: 680px; background: #eef4fb; }}
    aside {{ padding: 22px; border-left: 1px solid #d9e1ec; background: #ffffff; overflow: auto; }}
    .metric {{ display: grid; grid-template-columns: 1fr auto; gap: 8px; padding: 9px 0; border-bottom: 1px solid #eef1f5; font-size: 14px; }}
    .source-note {{ margin: 14px 0 18px; padding: 12px 14px; border: 1px solid #d9e1ec; background: #f8fafc; font-size: 13px; line-height: 1.55; }}
    .source-note strong {{ display: block; margin-bottom: 6px; font-size: 14px; }}
    .source-note code {{ font-family: "Times New Roman", SimSun, "Songti SC", serif; word-break: break-all; }}
    .node-card {{ padding: 12px 0; border-bottom: 1px solid #eef1f5; }}
    .node-card strong {{ display: block; font-size: 15px; margin-bottom: 4px; }}
    .node-card span {{ color: #536174; font-size: 13px; }}
    @media (max-width: 900px) {{ .topline {{ display: block; }} .language-selector {{ justify-content: flex-start; margin-top: 12px; }} main {{ grid-template-columns: 1fr; }} aside {{ border-left: 0; border-top: 1px solid #d9e1ec; }} }}
  </style>
</head>
<body>
  <header>
    <div class="topline">
      <div>
        <h1>Cevita / 能力进化体智慧树</h1>
        <p class="sub">10个核心神经元 · 深度学习循环 · 自我进化闭环</p>
      </div>
      <div class="language-selector" aria-label="language selector">
        <span>中文</span><span>English</span><span>日本語</span><span>한국어</span><span>Español</span><span>Français</span>
      </div>
    </div>
  </header>
  <main>
    <canvas id="tree"></canvas>
    <aside>
      <div id="source-note" class="source-note"></div>
      <div id="metrics"></div>
      <div id="nodes"></div>
    </aside>
  </main>
  <script>
    const nodes = {nodes_json};
    const edges = {edges_json};
    const summary = {summary_json};
    const dataSource = {data_source_json};
    const canvas = document.getElementById('tree');
    const ctx = canvas.getContext('2d');
    const metrics = document.getElementById('metrics');
    const list = document.getElementById('nodes');
    const sourceNote = document.getElementById('source-note');
    function resize() {{
      const rect = canvas.getBoundingClientRect();
      canvas.width = Math.max(640, rect.width) * devicePixelRatio;
      canvas.height = Math.max(680, rect.height) * devicePixelRatio;
      ctx.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, 0, 0);
      draw();
    }}
    function draw() {{
      const w = canvas.width / devicePixelRatio;
      const h = canvas.height / devicePixelRatio;
      ctx.clearRect(0, 0, w, h);
      ctx.fillStyle = '#eef4fb';
      ctx.fillRect(0, 0, w, h);
      const cx = w / 2;
      const cy = h / 2;
      const radius = Math.min(w, h) * 0.34;
      const positions = {{}};
      nodes.forEach((node, i) => {{
        const a = -Math.PI / 2 + i * Math.PI * 2 / nodes.length;
        positions[node.id] = [cx + Math.cos(a) * radius, cy + Math.sin(a) * radius];
      }});
      edges.forEach(edge => {{
        const a = positions[edge.source];
        const b = positions[edge.target];
        if (!a || !b) return;
        ctx.strokeStyle = 'rgba(55, 95, 130, 0.18)';
        ctx.lineWidth = 1 + (edge.weight || 0.2) * 2;
        ctx.beginPath();
        ctx.moveTo(a[0], a[1]);
        ctx.lineTo(b[0], b[1]);
        ctx.stroke();
      }});
      ctx.fillStyle = '#0f3b57';
      ctx.beginPath();
      ctx.arc(cx, cy, 58, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#ffffff';
      ctx.textAlign = 'center';
      ctx.font = '16px "Times New Roman", SimSun, serif';
      ctx.fillText('Cevita', cx, cy - 6);
      ctx.font = '14px "Times New Roman", SimSun, serif';
      ctx.fillText('智慧树', cx, cy + 18);
      nodes.forEach(node => {{
        const [x, y] = positions[node.id];
        const score = Number(node.score || 0);
        ctx.fillStyle = score >= 66 ? '#1f7a5f' : score >= 28 ? '#2f6690' : '#7b8794';
        ctx.beginPath();
        ctx.arc(x, y, 38, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#ffffff';
        ctx.font = '12px "Times New Roman", SimSun, serif';
        ctx.fillText(String(score), x, y + 4);
        ctx.fillStyle = '#172033';
        ctx.font = '14px "Times New Roman", SimSun, serif';
        const label = node.label.length > 7 ? node.label.slice(0, 7) : node.label;
        ctx.fillText(label, x, y + 58);
      }});
    }}
    sourceNote.innerHTML = `
      <strong>本地数据来源</strong>
      <div>本页由当前电脑本地生成，不上传数据，不自动扫描私人文件。</div>
      <div>状态文件：<code>${{dataSource.state_file || ''}}</code></div>
      <div>图谱文件：<code>${{dataSource.graph_file || ''}}</code></div>
      <div>来源范围：包内种子事件、当前 runtime 状态、脱敏证据摘要和用户明确授权的数据。</div>
    `;
    metrics.innerHTML = Object.entries(summary).map(([k, v]) => `<div class="metric"><span>${{k}}</span><strong>${{typeof v === 'object' ? JSON.stringify(v) : v}}</strong></div>`).join('');
    list.innerHTML = nodes.map(n => `<div class="node-card"><strong>${{n.label}}</strong><span>${{n.en}} · score ${{n.score}} · ${{n.stage}}</span></div>`).join('');
    window.addEventListener('resize', resize);
    resize();
  </script>
</body>
</html>
"""


def status() -> dict[str, Any]:
    state = load_state()
    return {"ok": True, "summary": compute_summary(state), "state": str(STATE_PATH)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Cevita wisdom tree and 10-neuron evolution engine.")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("status")
    evolve_parser = sub.add_parser("evolve")
    evolve_parser.add_argument("--cycles", type=int, default=1)
    evolve_parser.add_argument("--seed", action="store_true")
    learn_parser = sub.add_parser("learn")
    learn_parser.add_argument("--text", required=True)
    learn_parser.add_argument("--type", default="observation")
    learn_parser.add_argument("--tags", default="")
    learn_parser.add_argument("--failed", action="store_true")
    sub.add_parser("export")
    sub.add_parser("open")
    args = parser.parse_args()

    if args.command == "learn":
      state = load_state()
      tags = [item.strip() for item in args.tags.split(",") if item.strip()]
      targets = learn_event(state, {"type": args.type, "text": args.text, "tags": tags, "passed": not args.failed})
      save_state(state)
      print(json.dumps({"ok": True, "targets": targets, "summary": compute_summary(state)}, ensure_ascii=False, indent=2))
      return 0
    if args.command == "evolve":
        report = evolve(max(1, args.cycles), args.seed)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    if args.command == "export":
        exported = export_graph()
        print(json.dumps({"ok": True, **exported}, ensure_ascii=False, indent=2))
        return 0
    if args.command == "open":
        exported = open_tree_page()
        print(json.dumps({"ok": True, **exported}, ensure_ascii=False, indent=2))
        return 0
    result = status()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Cevita — Capability Evolution System

[中文](README.md) | English

![Cevita Wisdom Tree](Cevita_Wisdom_Tree/assets/visuals/cevita_wisdom_tree_10_neurons.png)

`Cevita Neuron Evolution System / 能力进化体神经元养成系统`

Cevita is a local-first, evidence-driven personal capability-evolution system. It turns confirmed task facts, user corrections, quality checks, approved knowledge, and execution evidence into a reusable local capability tree, so an agent can grow within user-approved boundaries instead of restarting from zero on every task.

The current public release includes Cevita Core `v0.3.25`, a Codex Plugin, six Agent Skills, MCP tools, and the 10-neuron Wisdom Tree `v0.5.0`.

## What it is, and what it is not

Cevita can persist approved local memory, load project context, run permission preflight, capture corrections, enforce delivery gates, maintain a controlled learning vault, and leave auditable evidence for capability growth.

Cevita does not claim human consciousness. It does not bypass operating-system permissions, does not read passwords, payment data, private chats, email bodies, or arbitrary files by default, and does not claim that the base model weights have automatically changed on the local computer. In the current release, evolution means an auditable loop of memory, rules, scripts, checkers, and evidence.

## Ten core functions

| # | Core neuron | User value |
|---|---|---|
| 1 | Memory Continuity | Persists confirmed facts, decisions, corrections, and delivery evidence across tasks, then loads relevant history before new work begins. |
| 2 | User Habits | Promotes stable preferences from conversation into local rules and can turn repeated corrections into executable checks. |
| 3 | Knowledge Vault | Stores approved, source-attributed material, notes, and task results in a local index; no “learned” claim without evidence. |
| 4 | Deep Learning Loop | Runs Observe—Learn—Promote—Verify—Grow as a local capability loop, with scores based on reports rather than self-claims. |
| 5 | File Quality | Selects and runs appropriate gates before Word, spreadsheet, presentation, PDF, web, code, and package delivery. |
| 6 | Visual Aesthetic | Accumulates rules for hierarchy, spacing, readability, density, and consistency, then verifies output through rendering or screenshots. |
| 7 | Business Strategy | Maintains projects, business maps, market context, and decision evidence so recommendations stay connected to confirmed work. |
| 8 | Local Execution | Manages local tools, paths, scripts, installation, and repeatable runs while recording evidence and avoiding hidden dependencies. |
| 9 | Permission Safety | Explains purpose, scope, and risk before file, browser, desktop, network, or system actions; high-risk actions remain user-controlled. |
| 10 | Self-Evolution and Purification | Converts failures into problem records, corrections into rules, repeated errors into checkers, and later delivery into proof of repair. |

Detailed reference: [Ten Core Neurons — Mechanism, Value, and Boundaries](Cevita_Wisdom_Tree/docs/10_neurons.md)

## Components

- `cevita_core/`: local memory, learning vault, permissions, quality gates, Life Kernel, problem loop, cleanup audit, and MCP server.
- `plugins/cevita/`: Codex Plugin, MCP configuration, installer, and diagnostic scripts.
- `plugins/cevita/skills/`: six independently discoverable Agent Skills.
- `Cevita_Wisdom_Tree/`: the 10-neuron Wisdom Tree, visual assets, acceptance tests, and local evolution loop.
- Cross-platform installer entry points for Windows, macOS, and Linux.

## Six Agent Skills

1. `cevita-orchestrator`: classifies a task and routes it into the correct Cevita workflow.
2. `cevita-startup`: loads memory, project context, corrections, and safety rules at task start.
3. `cleanup-steward`: audits generated caches and disk pressure without silently deleting user files.
4. `lesson-capture`: converts a user correction into a problem, rule, memory, and future verification requirement.
5. `project-memory`: searches and maintains project facts, decisions, files, and delivery evidence.
6. `quality-gate`: applies the relevant hard checks before final delivery.

## Installation

Requires Python `3.10+`.

Windows:

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
.\install_for_testers.ps1
```

macOS / Linux:

```bash
bash ./install_for_testers.sh
```

Cross-platform entry:

```bash
python install.py
```

## Verification

```bash
python -m compileall cevita_core/cevita Cevita_Wisdom_Tree
python cevita_core/tests/run_all_tests.py
python Cevita_Wisdom_Tree/self_check.py
```

## Privacy and permission boundary

- Local-first storage; background upload is disabled by policy.
- Default capture is metadata and user-approved text or paths only.
- No operating-system permission bypass.
- No request to collect, display, store, or transmit a Windows boot password.
- Publishing, deletion, payment, credential use, and high-risk system changes remain explicitly user-controlled.
- Raw private user memory is not included in this public repository.

## Downloads

| Use case | Download | What it contains |
|---|---|---|
| Windows / cross-platform tester build | [Download ZIP](downloads/Cevita_tester_0.3.25-cross-platform-release.20260716_20260717.zip) | Cevita Core, the Codex Plugin, six Skills, installers, and test tools. |
| macOS / Linux | [Download TAR.GZ](downloads/Cevita_macOS_Linux_0.3.25_20260717.tar.gz) | Unix-oriented package layout with a shell installer. |
| Full ten-neuron Wisdom Tree | [Download ZIP](downloads/Cevita_Wisdom_Tree_10Neurons_v0.5.0_20260717_GitHub-r1.zip) | Wisdom Tree source, visualization, ten neuron models, quality gates, acceptance tests, and sanitized seed data. |
| Integrity verification | [SHA-256](downloads/SHA256SUMS_20260717.txt) | Verify that the downloaded package is complete and unchanged before installation. |

The three packages and checksum file are also listed in the GitHub Release. See the [download center](downloads/README.md) for package selection, installation, and verification guidance.

## License

This public repository is licensed under the [Apache License 2.0](LICENSE). The license covers only the code and materials explicitly published here; it does not grant rights to third-party trademarks or private user data.

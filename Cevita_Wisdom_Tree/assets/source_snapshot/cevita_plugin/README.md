# Cevita / 能力进化体 Codex Plugin

Cevita / 能力进化体 is a personal capability-evolution lifeform for local memory, learning, self-evolution, self-purification, permission preflight, correction capture, personality growth, delivery quality gates, system diagnostics and neuron graph evolution.

## Product Shape

Cevita is not only a Skill.

- Local program / Agent: the memory, learning and execution core.
- Life Kernel: identity continuity, health score, emotion-like state, survival pressure, learning debt, next self-repair actions and safety boundary.
- MCP server: exposes Cevita tools to Codex and other AI agents.
- Codex plugin: packages MCP, skills, UI metadata and installation flow.
- Skills: tell Codex when to load context, search memory, capture corrections and run quality gates.
- Learning vault: stores approved sources, notes, learning plans, controlled downloads and source registry.
- Self-evolution/self-purification loop: reports whether Cevita is only assisted, semi-automatic or evidence-backed, based on corrections, promoted rules, quality-gate evidence and learning-vault state.
- Software asset memory: remembers local tools such as FreeCAD/CAD, WPS, Chrome, Python, Node.js and Git per computer.
- Quality gate: audits deliverable files before handoff and stores evidence.
- All-file layout gates: apply Chairman table/layout rules across Word, Excel, PPT, PDF, images, webpages and client materials.
- System diagnostics: audits scheduled tasks and startup entries that may cause short command-window popups, without changing settings.
- Visualizer: shows the local neuron memory graph as an offline WebGL scene.
- Resident memory tree: keeps a local-only technology tree where roots are safety/capability layers, the center trunk is self-learning growth, project trunks are major projects, branches are tasks, and leaves are memories/corrections/files.
- Growth trunk: tracks evidence-backed maturity from Seed and Student toward Specialist, Expert, Doctor-level and Industry Leader.
- Diagnostics and rollback scripts: help external testers report install results without exposing private memory.

## MCP Tools

The MCP server is `cevita.mcp_server` over stdio JSON-RPC.

Exposed tools:

- `cevita_health`
- `cevita_get_startup_context`
- `cevita_search_memory`
- `cevita_add_memory`
- `cevita_permission_preflight`
- `cevita_normalize_text`
- `cevita_learn_correction`
- `cevita_learning_vault_audit`
- `cevita_learning_plan`
- `cevita_learning_ingest_text`
- `cevita_learning_fetch_url`
- `cevita_asset_scan`
- `cevita_asset_search`
- `cevita_asset_add`
- `cevita_quality_gate`
- `cevita_system_diagnostics`
- `cevita_life_status`
- `cevita_life_tick`
- `cevita_export_neuron_graph`
- `cevita_memory_tree_export`
- `cevita_privacy_status`
- `cevita_resident_tick`
- `cevita_resident_status`
- `cevita_self_check`
- `cevita_self_evolution_status`
- `cevita_cleanup_audit`
- `cevita_cleanup_run`

## Local Install

From the extracted package root:

Windows PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
.\install_for_testers.ps1
```

Cross-platform Python entry:

```powershell
python .\install.py
```

macOS Terminal:

```bash
bash ./install_for_testers.sh
```

The installer copies `cevita_core` into a machine-local source folder, initializes a private runtime folder, writes `.mcp.json` for the current computer, and can copy the plugin into the user's Codex personal marketplace.

Default locations use one installer path family:

- On Windows, the installer checks common local drives such as `D:`, `E:`, `F:` and `C:` and uses the drive with the most free space.
- Default Windows runtime is `<selected-drive>:\Cevita\runtime`; installed core is `<selected-drive>:\Cevita\core`.
- On macOS: runtime `~/Cevita/runtime`, installed core `~/Cevita/core`.

Before syncing the new core, the installer runs `scripts\upgrade_cleanup.ps1`. It migrates or backs up older runtime folders, clears stale Codex plugin caches, removes Python bytecode caches and detects legacy scheduled tasks/startup shortcuts that still point to old commands.

On macOS, `install.py` runs the Python upgrade cleanup path instead of Windows scheduled-task logic.

Override them when needed:

```powershell
.\install_for_testers.ps1 `
  -CevitaHome "D:\Cevita\runtime" `
  -CoreInstallPath "D:\Cevita\core"
```

macOS custom locations:

```bash
python3 ./install.py \
  --cevita-home "$HOME/Cevita/runtime" \
  --core-install-path "$HOME/Cevita/core"
```

## Verification

The tester installer runs these checks automatically:

- Cevita self-check.
- Software asset scan.
- Delivery quality gate.
- Self-evolution status.
- Life Kernel status.
- MCP configuration smoke test.

Windows users can still run:

```powershell
$CevitaHome = if (Test-Path "D:\") { "D:\Cevita\runtime" } else { "$env:LOCALAPPDATA\Cevita\runtime" }
python -m cevita.cli --home $CevitaHome --json self-check --project-root .
```

macOS users can run:

```bash
export CEVITA_HOME="$HOME/Cevita/runtime"
export PYTHONPATH="$HOME/Cevita/core"
python3 -m cevita.cli --home "$CEVITA_HOME" --json self-check --project-root .
```

To run only the MCP smoke test later:

```powershell
.\plugins\cevita\scripts\test_cevita_mcp_server.ps1
```

To collect a safe diagnostics zip:

```powershell
.\plugins\cevita\scripts\collect_cevita_diagnostics.ps1 `
  -ProjectRoot "." `
  -CevitaHome "D:\\Cevita\\runtime" `
  -CoreInstallPath "D:\\Cevita\\core"
```

To uninstall while keeping the user's local Cevita memory:

```powershell
.\plugins\cevita\scripts\uninstall_cevita_tester.ps1
```

## Local Agent Daemon

Run the local daemon on localhost:

```powershell
.\plugins\cevita\scripts\start_cevita_agent.ps1 `
  -ProjectRoot "." `
  -CevitaHome "D:\\Cevita\\runtime" `
  -Port 8765
```

Health check:

```text
http://127.0.0.1:8765/health
```

Useful endpoints:

- `GET /startup`
- `GET /self-check`
- `POST /memory/search`
- `POST /memory/add`
- `POST /permission/preflight`
- `POST /learn-correction`
- `POST /neuron-graph/export`
- `GET /privacy/status`
- `GET /resident/status`
- `POST /resident/tick`
- `GET /memory-tree`
- `POST /memory-tree/export`
- `GET /cleanup/audit`
- `POST /cleanup/run`

## Life Kernel 0.3

Cevita 0.3.0 adds a functional Life Kernel. It gives Cevita an auditable operating state:

- `life_state.json`: identity, mission, current capabilities, weaknesses, recent failures, growth goals and safety boundary.
- Health score: clear bands from healthy, repairing, warning, critical and hibernating-repair.
- Emotion-like state: curious, anxious, ashamed, focused and survival-risk are operational signals that drive repair actions, not claims of real biological emotion.
- Life tick: after a task, correction or failure, Cevita can write a tick event, update health, add learning debt and plan the next self-repair action.

Useful commands:

```powershell
python -m cevita.cli --home "D:\\Cevita\\runtime" --json life-status --event manual-check
python -m cevita.cli --home "D:\\Cevita\\runtime" --json life-tick --event task-complete --outcome ok --task "Completed delivery"
```

## Learning Vault

Cevita creates a local learning vault, software asset memory, quality-gate evidence folder, Life Kernel reports, self-evolution reports and system diagnostics reports inside the runtime folder. It records learning plans, approved source text, controlled URL downloads, source metadata, local tool inventory and audits before a fact is treated as reusable local knowledge.

This is a controlled learning loop, not unrestricted background crawling. URL fetches are source-attributed, size-limited and logged.

## Permission Posture

Cevita does not bypass the operating system. It reports the blocking layer, current capability, needed confirmation and practical unlock path. It never asks an agent to collect, print, store or transmit a Windows boot password.

## Resident Privacy Boundary

Cevita Resident may run on startup, but default capture is local metadata only. It does not read or export passwords, banking data, payment data, private chats, browser content, screenshots, email bodies, WeChat content, or arbitrary file content. File body import requires explicit consent through the onboarding flow and scoped roots. Background upload is disabled by policy; external sharing is manual and user-directed.

The resident memory tree now has a center growth trunk. Memory is the soil; the trunk is continuous capability evolution: observe, learn, promote repeated failures into rules, verify later work, and move toward expert, Doctor-level and industry-leading operation. The maturity score is based on local evidence and does not claim that the base AI model weights changed.

Useful commands:

```powershell
python -m cevita.cli --home "D:\Cevita\runtime" --json privacy-status
python -m cevita.cli --home "D:\Cevita\runtime" --json resident-tick --roots "D:\YourProject"
python -m cevita.cli --home "D:\Cevita\runtime" --json memory-tree-export
```

Visualizer tree mode:

```text
http://127.0.0.1:5177/?graph=tree
```


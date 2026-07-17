# Cevita / 能力进化体 Tester Install

This package is a cross-platform tester build of **Cevita / 能力进化体** for Windows, macOS and Linux. HarmonyOS, Android and iOS use the Web/PWA edition in this release; no native mobile-store package is claimed.

Cevita is a personal capability-evolution lifeform. It learns from the user's corrections, memory, work habits, local project context, approved learning sources, software assets, self-evolution audits and quality-gate evidence, then grows a local neuron-style knowledge graph over time.

This is a universal zip tester package, not yet a signed Windows installer, signed macOS `.pkg`, or notarized `.dmg`.

## What Is Included

- Cevita local core: memory, Life Kernel, permissions, learning vault, quality gates, system diagnostics, cleanup, daemon and MCP server.
- Cevita Codex plugin: metadata, skills, scripts and MCP configuration.
- Cevita neuron graph visualizer: optional offline WebGL viewer.
- `install.py`: cross-platform installer that detects Windows/macOS and writes local paths automatically.
- `install_for_testers.ps1`: Windows PowerShell entry.
- `install_for_testers.sh`: macOS/Linux shell entry.
- `docs`: pilot onboarding, release notes and tester feedback template.

Private runtime memory from the source computer is not included.

## Current Tester Capabilities

- Persistent local memory and correction capture.
- Life Kernel 0.3: identity continuity, mission, health score, emotion-like state, survival pressure, learning debt, next self-repair actions and strict safety boundary.
- Assisted self-evolution and self-purification loop: observe failures, capture corrections, promote repeated mistakes into rules/checkers, verify later outputs and write evidence.
- Contextual speech-to-text normalization for Cevita-related phrases only.
- Local learning vault for approved sources, notes, learning plans and controlled downloads.
- Local software asset memory for tools such as FreeCAD/CAD, WPS, Chrome, Python, Node.js and Git.
- Permission preflight with clear allow/block reason and unlock path.
- Delivery quality gates for documents, slides, packages and visual work.
- Chairman all-file layout gates for Word/WPS, Excel/WPS, PPT, PDF, images, webpages and client materials.
- Chairman file style gates for company VI workflow, no italic text, compact DOCX spacing and DOCX/XLSX content-density table widths.
- Scheduled-task/startup diagnostics on Windows; safe platform-aware diagnostics on other systems.
- Cleanup audit for generated files and rebuildable caches.
- Neuron graph export including learning-vault and quality-gate evidence.
- First licensing layer: local machine fingerprint, activation request file, machine-bound license file, RSA public-key signature validation, optional hard-block enforcement and license status reporting.
- Commercial activation layer: order records, customer activation keys, online activation endpoint, local license installation and one-order seat enforcement.
- Automatic update layer: update manifest check, version comparison, package download and SHA256/size verification before an installer prompt.

The tester build does not bypass operating-system security and does not perform uncontrolled background crawling. Learning sources must be approved, source-attributed, size-limited and auditable.

Self-evolution status is honest by design: the tester build can evolve local rules, memory, quality gates, learning plans and workflow behavior. It does not silently modify the base AI model weights.

Licensing status is also honest by design: this build includes a practical anti-copy layer, not an impossible-to-crack DRM claim. It can generate an activation request for one computer, verify an RSA-signed license bound to that computer fingerprint, hard-block runtime checks when `CEVITA_REQUIRE_LICENSE=1` or `--require-license` is enabled, and use the included activation server to issue one-machine commercial seats from an order id plus customer activation key. The private signing key is not shipped inside the public tester package. Payment collection, app-store fulfillment and public account management still need to be connected to the chosen sales platform.

## Requirements

Windows:

- Windows 10/11.
- PowerShell 5 or newer if using `install_for_testers.ps1`.
- Python 3.10 or newer.
- Node.js 18 or newer only if you want to run the visualizer.

macOS:

- macOS with Terminal access.
- Python 3.10 or newer, usually available as `python3`.
- Node.js 18 or newer only if you want to run the visualizer.

Linux:

- A current x86_64 or ARM64 distribution with Terminal access.
- Python 3.10 or newer, usually available as `python3`.
- Node.js 18 or newer only if you want to run the visualizer.

Codex is optional for the core CLI/MCP smoke tests, but gives the richest experience because this package includes a Codex plugin and skills.

## Quick Install

1. Extract the zip file.
2. Open a terminal in the extracted folder.
3. Run the command for your system.

Windows PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
.\install_for_testers.ps1
```

Windows using the cross-platform installer:

```powershell
python .\install.py
```

Windows install with a license file and hard license enforcement:

```powershell
.\install_for_testers.ps1 -LicenseFile .\license.json -RequireLicense -ActivationCustomer "Tester Name"
```

Windows using the cross-platform installer with a license file:

```powershell
python .\install.py --license-file .\license.json --require-license --activation-customer "Tester Name"
```

macOS Terminal:

```bash
bash ./install_for_testers.sh
```

macOS using Python directly:

```bash
python3 ./install.py
```

Linux Terminal:

```bash
bash ./install_for_testers.sh
```

macOS install with a license file and hard license enforcement:

```bash
python3 ./install.py --license-file ./license.json --require-license --activation-customer "Tester Name"
```

## Default Install Locations

Windows:

- If `D:` exists: runtime memory `D:\Cevita\runtime`, installed core `D:\Cevita\core`.
- If `D:` does not exist: runtime memory `%LOCALAPPDATA%\Cevita\runtime`, installed core `%LOCALAPPDATA%\Cevita\core`.

macOS:

- Runtime memory `~/Cevita/runtime`.
- Installed core `~/Cevita/core`.
- Codex personal plugin copy `~/cevita_marketplace/plugins/cevita`.

The installer avoids creating a second default copy under `Documents\Cevita`. This prevents old commands from continuing to call an older runtime.

Custom locations:

```bash
python3 ./install.py \
  --cevita-home "$HOME/Cevita/runtime" \
  --core-install-path "$HOME/Cevita/core"
```

Windows PowerShell custom locations:

```powershell
.\install_for_testers.ps1 `
  -CevitaHome "D:\Cevita\runtime" `
  -CoreInstallPath "D:\Cevita\core"
```

## Upgrade Cleanup

Cevita 0.3.3 runs upgrade cleanup before installing the new core. It:

- migrates or backs up old runtime/core folders instead of deleting private memory;
- clears stale Codex plugin caches for old Cevita builds so the agent reloads the current package;
- removes Python `__pycache__` folders from the install tree;
- detects old Windows startup shortcuts and scheduled tasks when using the Windows PowerShell path;
- writes an upgrade report under `runtime/reports/upgrade_cleanup`.

If Windows requires administrator rights to disable an old scheduled task, the installer records the exact follow-up command instead of pretending it succeeded.

## Codex Configuration

The cross-platform `install.py` installer also copies the Cevita plugin to the user's personal Codex marketplace:

```text
~/cevita_marketplace/plugins/cevita
```

It updates:

```text
~/.codex/config.toml
```

before doing so, it writes a timestamped backup beside the config file. Use this option if you only want to install the core and skip Codex config changes:

```bash
python3 ./install.py --skip-codex-config
```

Windows `install_for_testers.ps1` calls the same Codex refresh path and then runs `codex_config_smoke_test.py`. This catches stale `0.3.2` plugin pointers and missing Cevita MCP enable flags during installation.

After installation, restart Codex so the plugin cache and MCP configuration reload.

## Expected Result

The installer should finish with:

```text
Cevita tester install completed.
```

It also runs:

- Python core smoke test.
- Cleanup smoke test.
- Cevita self-check.
- Cevita delivery evidence protocol audit.
- Cevita self-evolution/self-purification status audit.
- Cevita Life Kernel status audit.
- Local software asset scan.
- Delivery quality gate against the install docs.
- MCP configuration smoke test.

Windows PowerShell installation additionally creates a diagnostics package and checks Windows scheduled-task/startup popup sources.

## Useful Commands

Windows PowerShell:

```powershell
$CevitaHome = if (Test-Path "D:\") { "D:\Cevita\runtime" } else { "$env:LOCALAPPDATA\Cevita\runtime" }
python -m cevita.cli --home $CevitaHome --json self-check
```

macOS Terminal:

```bash
export CEVITA_HOME="$HOME/Cevita/runtime"
export PYTHONPATH="$HOME/Cevita/core"
python3 -m cevita.cli --home "$CEVITA_HOME" --json self-check
```

Run a quality gate:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json quality-gate --paths ./INSTALL_FOR_TESTERS.md --required-terms Cevita 能力进化体
```

Create a commercial order and give the customer only the order id plus activation key:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json license-order-create --customer "Customer Name" --order-id CEVITA-ORDER-001 --seats 1 --amount-due 99 --currency USD
```

After payment is confirmed, record the payment:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json license-payment-record --order-id CEVITA-ORDER-001 --amount 99 --currency USD --provider manual --payment-ref PAY-001
```

Run an activation/update server for testing:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json license-server --private-key ./issuer_private_key.json --issuer-token "change-this-token" --update-manifest ./latest.json
```

Activate one customer computer online:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json license-online-activate --server-url https://example.com --order-id CEVITA-ORDER-001 --activation-key CEVITA-ACT-XXXX-XXXX-XXXX-XXXX
```

Create and check an update manifest:

```bash
python3 -m cevita.cli --json update-manifest --package ./Cevita_installer.zip --version 0.3.25 --download-url https://example.com/Cevita_installer.zip --out ./latest.json
python3 -m cevita.cli --json update-check --manifest https://example.com/latest.json
python3 -m cevita.cli --json update-download --manifest https://example.com/latest.json
```

Audit the delivery evidence protocol:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json delivery-protocol --task "tester package verification" --project-root .
```

Audit self-evolution/self-purification status:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json self-evolution-status
```

Audit Life Kernel status:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json life-status --event manual-check
```

Show this computer's Cevita machine fingerprint:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json license-fingerprint
```

Check Cevita license status:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json license-status
```

Write this computer's activation request:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json license-request --customer "Tester Name" --plan tester
```

Install a license file issued for this computer:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json license-install --source ./license.json
```

Hard-check whether this computer may run in licensed mode:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json license-enforce --required
```

Issuer-only: issue a license with an offline private key. This command is for the maintainer, not external testers:

```bash
python3 -m cevita.cli --home "$CEVITA_HOME" --json license-issue --customer "Tester Name" --license-id "CEVITA-TEST-001" --plan tester --private-key /secure/path/issuer_private_key.json
```

Diagnose short Windows command windows:

```powershell
python -m cevita.cli --home $CevitaHome --json system-diagnostics
```

## Codex And Other Agents

Codex gets the richest experience because this package includes a Codex plugin, skills and `.mcp.json`.

Other local agents can still use the Cevita core when they can run local commands or connect to an MCP stdio server:

- Python CLI: `python -m cevita.cli --home <runtime> self-check`
- MCP server: `python -m cevita.mcp_server` with `CEVITA_HOME` and `PYTHONPATH` set.
- Claude Code or similar coding agents can call the CLI/MCP tools if their local environment allows custom commands or MCP configuration.

The current package is Codex-first, MCP-compatible, and not yet a polished one-click extension for every agent. For non-Codex agents, use `docs/AGENT_COMPATIBILITY.md`.

## Optional Visualizer

Windows:

```powershell
.\install_for_testers.ps1 -RunVisualizerBuild
cd .\cevita_visualizer
npm run dev -- --port 5177
```

macOS:

```bash
cd ./cevita_visualizer
npm install
npm run dev -- --port 5177
```

Then open:

```text
http://127.0.0.1:5177/
```

## Notes For Testers

- The runtime folder is local to your computer.
- The package does not include the original owner's private Cevita runtime.
- The plugin `.mcp.json` is rewritten by the installer for your local Python and runtime paths.
- Cevita reports permission state and unlock paths; it does not bypass operating-system security.
- The first licensing layer is machine-bound. A copied license file fails on another computer because the machine fingerprint changes.
- `permissions/activation_request.json` is the tester's machine activation request. Send that request to the issuer to create a matching license.
- The package verifies RSA signatures with a built-in public key. The private signing key must stay outside tester packages.
- `license-issue --dev-insecure` exists only for local smoke tests; do not use it for paid users or external testers.
- This is still not final commercial anti-crack protection. Production should add server activation, account/payment binding, seat records and revocation.
- The SHA256 checksum is optional. It is only for confirming the zip copied correctly, not an install password.

## Uninstall Or Roll Back

Windows PowerShell uninstall keeps local Cevita memory by default:

```powershell
.\plugins\cevita\scripts\uninstall_cevita_tester.ps1
```

macOS manual rollback for tester builds:

```bash
rm -rf "$HOME/Cevita/core"
rm -rf "$HOME/cevita_marketplace/plugins/cevita"
```

Keep `~/Cevita/runtime` if you want to preserve local memory. Archive it instead of deleting it when the memory may be useful later.

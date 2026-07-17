---
name: cleanup-steward
description: Use after substantial local work, long-running Codex tasks, builds, browser tests, generated previews, or when the Chairman mentions C drive space, cache, slowness, redundant files, moving outputs to D/E drive, or task-end cleanup. Audits Cevita/Codex generated files and optionally cleans or migrates them with logs.
---

# Cleanup Steward

Use Cevita as a C-drive space steward after work that creates caches, previews, screenshots, test runtimes or build output.

## Workflow

1. Prefer MCP audit:

```text
cevita_cleanup_audit
```

Use arguments such as:

```json
{
  "project_root": "<current workspace>",
  "archive_root": "E:\\cevita_archive",
  "include_system_temp": false,
  "include_heavy_dev": false,
  "write_report": true
}
```

2. If MCP is not available, run:

```powershell
cevita cleanup-audit --project-root "<current workspace>" --archive-root "E:\cevita_archive"
```

3. For execution, keep the default dry-run unless the Chairman has authorized cleanup:

```text
cevita_cleanup_run
```

Safe default execution only removes rebuildable Cevita test runtimes and scaffolds. Moving generated evidence/previews requires `move_generated: true`. Heavy dev caches such as `node_modules` require explicit inclusion.

## Rules

- Do not delete final deliverables, source code, business documents, credentials, server keys or user-provided files.
- Prefer moving generated evidence to D/E archive over deleting when the file may be useful for audit.
- Write cleanup reports and audit logs.
- If Windows blocks a file because another process is using it, report the blocking process/path and leave it for the next cleanup run.


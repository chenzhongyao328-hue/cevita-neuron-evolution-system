---
name: project-memory
description: Use when work involves one of the user's ongoing projects, multiple business lines, project state, accepted versions, next actions, contacts, or strategic context. Reads and updates Cevita project cards so AI work is not isolated by conversation.
---

# Project Memory

Every serious project should have a project card under the Cevita runtime.

## Project Card Fields

- `project_id`
- `name`
- `status`
- `owner`
- `goal`
- `current_state`
- `accepted_assets`
- `open_questions`
- `quality_gates`
- `recent_lessons`
- `next_actions`

## Workflow

1. Detect project from cwd, file names, user text, and recent context.
2. Prefer MCP:

```text
cevita_get_startup_context
cevita_search_memory
cevita_add_memory
```

3. If MCP is not available, load startup pack with CLI:

```powershell
cevita startup --project "<project_id>" --task "<task>"
```

4. Add project facts with:

```powershell
cevita memory-add --type fact --project "<project_id>" --text "<fact>"
```

5. Keep cross-project business map in the Global Memory Kernel instead of duplicating it in every project.


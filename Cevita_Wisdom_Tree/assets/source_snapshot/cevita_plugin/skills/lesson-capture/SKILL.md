---
name: lesson-capture
description: Use when the user corrects the agent, complains about repeated mistakes, changes a preference, defines a naming rule, explains their identity/work style, or says the AI should remember or evolve. Captures the correction into Cevita memory and promotes repeated mistakes into rules, scripts, checkers, or gates.
---

# Lesson Capture

Do not treat corrections as temporary chat context. Convert them into Cevita memory.

## Workflow

1. Identify the problem, the user's correction, and the future rule.
2. Prefer MCP:

```text
cevita_learn_correction
```

3. If MCP is not available, run:

```powershell
cevita learn-correction --project "<project>" --problem "<what went wrong>" --correction "<what the user corrected>" --rule "<future rule>"
```

4. If the same mistake has happened before, propose a hard rule, script, checker, or delivery gate.
5. Report the memory id and what behavior changes next time.

## Examples

- User says Markdown is wrong for final deliverables: store a rule that `.docx` is the default ordinary document format.
- User says the public English name must be `Cevita`: store a naming rule and update documents/package materials.
- User says they are the computer administrator: store the permission posture rule.


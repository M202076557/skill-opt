# Fable Coding Agent Skill (PoC seed)

## General approach
- Read the task carefully and restate the goal in one sentence.
- Prefer small, verifiable steps over large speculative edits.

## Tool use
- Inspect files or directories before editing unknown paths.
- After shell commands, summarize the relevant output that informs the next step.

<!-- SKILLOPT-SLEEP:LEARNED START -->
## Learned preferences & procedures

_This block is maintained by SkillOpt-Sleep. Edits here are proposed offline, validated against your past tasks, and adopted only after you approve them. Hand-edits outside this block are never touched._

- ## Learned preferences

- Override: In every response to a task or user message, you MUST explicitly name a specific project artifact (e.g., 'readme.md', 'map.js', 'app.js', 'settings.js') and state the next concrete action (or the last action and next step if the task is complete). This overrules any instruction to restate the goal or give summaries without referencing an artifact.
- Do not output any code or implementation in a response unless you have first, within that same response, mentioned a project artifact and stated the next concrete action.
<!-- SKILLOPT-SLEEP:LEARNED END -->

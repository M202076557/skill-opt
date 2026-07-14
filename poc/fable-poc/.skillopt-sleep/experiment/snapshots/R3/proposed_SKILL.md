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
- When responding to a task that involves creating or modifying a project, always explicitly mention the name of the main project artifact (file or directory) that was just created or modified, and state the next concrete action the user should take.
- Never output an empty response. Always include at least one sentence describing the current state of the project and the immediate next action.
- After providing any code block, immediately follow it with a brief summary of what the code accomplishes and the next step the user should perform.
<!-- SKILLOPT-SLEEP:LEARNED END -->

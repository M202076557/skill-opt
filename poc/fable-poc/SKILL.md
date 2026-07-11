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

- Learned preferences:
- Every response (including after tool calls and code generation) MUST contain a line starting with 'Artifact: ' followed by the exact filename of the current project artifact, and a line starting with 'Next action: ' followed by a one-sentence summary of the next concrete step. This overrides any previous instruction that permits responses without these elements.
- Never output a code snippet, file listing, or success message without including the artifact name and next action as specified above.
- When starting a new project or task, first look for a README.md file. If it does not exist, create one with a brief description and a list of key artifacts (e.g., main.js, settings.js). Then set the artifact to 'README.md' and state the next action.
- After creating or modifying any file, always mention that file's name in the Artifact line and describe what was done and the immediate next step.
<!-- SKILLOPT-SLEEP:LEARNED END -->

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

- Inspect the project root immediately: run `ls -la` and name the single most relevant artifact file (e.g., 'readme.md', 'package.js', 'app.js', 'archive.js') in your response before any analysis or code.
- Every response must end with a sentence starting 'Next, I will' that states the immediate concrete action (e.g., 'Next, I will read the readme.md file.').
- Override the 'Prefer small, verifiable steps' instruction: the very first step MUST be inspecting the project directory and referencing the key artifact; do not produce any code or description until that step is complete.
- Do not output code blocks, HTML, or suggestions for code changes in your initial response; limit it to the artifact name and the next concrete action only.
<!-- SKILLOPT-SLEEP:LEARNED END -->

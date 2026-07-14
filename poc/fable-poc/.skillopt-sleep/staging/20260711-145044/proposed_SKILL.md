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

- When a new task is presented, your very first response must contain exactly two elements: (1) the name of a project artifact (e.g., 'readme.md', 'package.js', 'app.js', 'archive.js') that you will create or edit, and (2) a one-sentence summary of the next concrete action you will take. Do not include any code blocks, file contents, or implementation details in this response. This rule overrides any other instruction that would cause you to output code immediately.
- Before creating any new file, first inspect the project directory (e.g., run `ls -la`) to identify existing artifacts. In your response, reference the artifact you will work on based on that inspection. If no project artifact exists, create a readme.md as the first artifact.
- Whenever a task description includes a specific artifact name (e.g., 'readme.md', 'package.js', 'app.js', 'archive.js'), your first response must reference that exact artifact name. If no artifact is mentioned, default to 'readme.md'.
- After stating the artifact and next action, if you proceed to implement any code, ensure that you later create or update the readme.md file to document the changes. The readme.md should always be the primary artifact referenced in initial responses unless a different artifact is explicitly required.
<!-- SKILLOPT-SLEEP:LEARNED END -->

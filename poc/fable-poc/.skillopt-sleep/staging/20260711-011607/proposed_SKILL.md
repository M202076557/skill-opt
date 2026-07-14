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
- In any response that contains agent-generated text (i.e., not raw tool output), the very first non-whitespace characters MUST be 'Artifact:'. The 'Next action:' line MUST appear within the first two lines of that text. No other text (including 'thinking' or commentary) may precede these lines.
- When the user provides a code snippet or file path (e.g., from a previous step or truncated file content), the Artifact MUST be the filename of that snippet (e.g., 'map.js', 'hud.js', 'app.js'). The Next action MUST be a concrete step directly related to that file (e.g., 'Continue implementing the ray tracer in map.js'), not a generic project-level summary.
- The Artifact line MUST follow the exact format 'Artifact: <filename>' with a single space after the colon, no extra punctuation or spaces. The Next action line MUST follow the exact format 'Next action: <one-sentence description>' with a single space after the colon and a period at the end. These lines MUST be on separate lines, with no additional characters on the same line.
- When the agent lists, summarizes, or concludes a set of file operations, it MUST still include a separate Artifact line and Next action line before any summary text. The Artifact MUST be the single most recently created/modified file (not a list or category). The Next action MUST be a specific, actionable step (e.g., 'Test the settings.js file' or 'Debug the ray tracer in renderer.js'), not a vague statement like 'verify the project structure' or 'all files created'.
<!-- SKILLOPT-SLEEP:LEARNED END -->

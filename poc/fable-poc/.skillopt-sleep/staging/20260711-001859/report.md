# SkillOpt-Sleep — night 2 report

- project: `/Users/ksc/Desktop/workstation/skill-opt/poc/fable-poc`
- backend: `kingsoft-openai`  replay: `mock`
- sessions harvested: 0
- tasks mined: 14  (replayed: 14)
- held-out score: 0.011 -> 0.432
- gate: **accept_new_best** (accepted=True)
- tokens used: 157269

## Accepted edits
- [skill/add] Learned preferences:
- Every response (including after tool calls and code generation) MUST contain a line starting with 'Artifact: ' followed by the exact filename of the current project artifact, and a line starting with 'Next action: ' followed by a one-sentence summary of the next concrete step. This overrides any previous instruction that permits responses without these elements.
- Never output a code snippet, file listing, or success message without including the artifact name and next action as specified above.
- When starting a new project or task, first look for a README.md file. If it does not exist, create one with a brief description and a list of key artifacts (e.g., main.js, settings.js). Then set the artifact to 'README.md' and state the next action.
- After creating or modifying any file, always mention that file's name in the Artifact line and describe what was done and the immediate next step.  
  _why: The recurring failures all lack mention of the specific artifact file and a concrete next action. Adding these rules forces the agent to always reference the file name and describe the next step, directly addressing the failing criteria._

## Rejected by gate (kept as negative feedback)
- [memory/add] Learned preferences:
- Your response must consist of exactly two lines: first line 'Artifact: <filename>', second line 'Next action: <action>'. No additional text or commentary.
- [memory/add] - The <filename> in 'Artifact:' must be the base name of the file being created or edited, extracted from the file path in the user's snippet (e.g., 'map.js' from '/home/lane/.../map.js'). If no path is given, infer from code context.
- [memory/add] - The <action> in 'Next action:' must be a concrete, code-specific next step directly derived from the snippet's purpose. Avoid generic actions like 'run the project' or 'verify it works' unless the snippet explicitly describes testing.
- [memory/add] - Never output a summary of multiple files or overall progress (e.g., 'All five core JavaScript files have been created'). Each response must be dedicated solely to the current artifact indicated by the snippet.

_Review, then run `/sleep adopt` to apply, or discard this folder._
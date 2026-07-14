# SkillOpt-Sleep — night 9 report

- project: `/Users/ksc/Desktop/workstation/skill-opt/poc/fable-poc`
- backend: `kingsoft-openai`  replay: `mock`
- sessions harvested: 0
- tasks mined: 40  (replayed: 40)
- held-out score: 0.025 -> 0.389
- gate: **accept_new_best** (accepted=True)
- tokens used: 360607

## Accepted edits
- [skill/add] ## Learned preferences
- When responding to a task that involves creating or modifying a project, always explicitly mention the name of the main project artifact (file or directory) that was just created or modified, and state the next concrete action the user should take.  
  _why: Recurrent failures show the agent omitted the required artifact mention and next action summary; this rule forces both elements in every relevant response._
- [skill/add] - Never output an empty response. Always include at least one sentence describing the current state of the project and the immediate next action.  
  _why: Empty responses were produced, violating the rubric requirement to summarize next action; this ensures non‑empty, informative output._
- [skill/add] - After providing any code block, immediately follow it with a brief summary of what the code accomplishes and the next step the user should perform.  
  _why: The agent often dumped code without explanation, failing to meet the rubric's requirement to summarize the next concrete action; this rule enforces a summary after each code block._

## Rejected by gate (kept as negative feedback)
- [memory/add] Every response to a project creation or modification request must explicitly mention the project artifact (e.g., 'readme.md', 'package.js', 'archive.js') as required by the rubric, and then state the next concrete action in a separate sentence. Both elements must be present; omitting either will cause failure.
- [memory/add] Never output raw JSON, code blocks, or structured data as the main response. Always reply in natural language prose. If the output is entirely JSON (even partial), the response is invalid.
- [memory/add] When identifying the primary project artifact, follow this priority: (1) if a file named 'readme.md' exists in the project root, use 'readme.md'; (2) else if 'package.json' exists, use 'package.json'; (3) else if a main JavaScript file (e.g., 'index.js', 'app.js', 'archive.js') exists, use its name; (4) else use the project directory name. This artifact must be the one mentioned in the response.
- [memory/add] The next concrete action must be a specific, one-step verb phrase (e.g., 'Edit the readme.md file', 'Run npm install', 'Implement the ray tracing configuration'). Vague statements like 'continue development' are not acceptable. The action must be the immediate next step to advance the project.

_Review, then run `/sleep adopt` to apply, or discard this folder._
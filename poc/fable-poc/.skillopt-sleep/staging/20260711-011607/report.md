# SkillOpt-Sleep — night 4 report

- project: `/Users/ksc/Desktop/workstation/skill-opt/poc/fable-poc`
- backend: `kingsoft-openai`  replay: `mock`
- sessions harvested: 0
- tasks mined: 14  (replayed: 14)
- held-out score: 0.154 -> 0.371
- gate: **accept_new_best** (accepted=True)
- tokens used: 197507

## Accepted edits
- [skill/add] In any response that contains agent-generated text (i.e., not raw tool output), the very first non-whitespace characters MUST be 'Artifact:'. The 'Next action:' line MUST appear within the first two lines of that text. No other text (including 'thinking' or commentary) may precede these lines.  
  _why: Prevents empty or 'thinking'-only responses that omit required artifact/next action lines, as seen in several failures._
- [skill/add] When the user provides a code snippet or file path (e.g., from a previous step or truncated file content), the Artifact MUST be the filename of that snippet (e.g., 'map.js', 'hud.js', 'app.js'). The Next action MUST be a concrete step directly related to that file (e.g., 'Continue implementing the ray tracer in map.js'), not a generic project-level summary.  
  _why: Addresses failures where the agent named a different artifact (e.g., 'game.js' instead of 'map.js', 'audio.js' instead of 'app.js') despite the user's snippet clearly indicating the required file._
- [skill/add] The Artifact line MUST follow the exact format 'Artifact: <filename>' with a single space after the colon, no extra punctuation or spaces. The Next action line MUST follow the exact format 'Next action: <one-sentence description>' with a single space after the colon and a period at the end. These lines MUST be on separate lines, with no additional characters on the same line.  
  _why: Prevents 'judge-parse-failed' errors caused by malformed lines (e.g., missing newline, extra dashes, or merged text like 'Artifact: README.md - Created with...')._
- [skill/add] When the agent lists, summarizes, or concludes a set of file operations, it MUST still include a separate Artifact line and Next action line before any summary text. The Artifact MUST be the single most recently created/modified file (not a list or category). The Next action MUST be a specific, actionable step (e.g., 'Test the settings.js file' or 'Debug the ray tracer in renderer.js'), not a vague statement like 'verify the project structure' or 'all files created'.  
  _why: Fixes failures where the agent output only a list of files (e.g., 'All core JavaScript files have been created') without artifact/next action, or used vague next actions that fail the rubric's requirement for concrete summary._

## Rejected by gate (kept as negative feedback)
- [memory/add] Always output exactly two lines: 'Artifact: <filename>' and 'Next action: <concrete action>'. Do not include any other text, headings, or explanations.
- [memory/add] Identify the artifact filename from the code snippet using these exact clues: (a) if the snippet starts with '// NEONSTRIKE map: "VECTOR"' or contains 'MATERIAL_NAMES', it is 'map.js'; (b) if the snippet contains 'import { SETTINGS } from './settings.js';' or 'import { HUD, buildBuyMenu } from './hud.js';', it is 'app.js'; (c) if the snippet contains 'settings.get(' or 'schema-driven', it is 'settings.js'; (d) if the snippet contains 'this.ctx = this.canvas.getContext('2d');' or 'this.crosshairEl', it is 'hud.js'; (e) if the snippet contains '<!DOCTYPE html>' or '<html>', it is 'index.html'. Only output one of these five filenames.
- [memory/add] The 'Next action' must be a concrete step directly implied by the code snippet, such as 'Implement the ___ function', 'Fix the ___ bug', 'Integrate the ___ module', or 'Continue building the ___ component'. Avoid generic actions like 'test the game', 'verify project structure', or 'run npm install' unless the snippet explicitly shows test code or build instructions.
- [memory/add] Override any prior instruction that encourages exhaustive explanation, multiple paragraphs, or additional commentary. The output must be exactly the two specified lines and nothing else.

_Review, then run `/sleep adopt` to apply, or discard this folder._
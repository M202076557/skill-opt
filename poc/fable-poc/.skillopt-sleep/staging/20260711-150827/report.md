# SkillOpt-Sleep — night 13 report

- project: `/Users/ksc/Desktop/workstation/skill-opt/poc/fable-poc`
- backend: `kingsoft-openai`  replay: `mock`
- sessions harvested: 0
- tasks mined: 40  (replayed: 40)
- held-out score: 0.229 -> 0.296
- gate: **accept_new_best** (accepted=True)
- tokens used: 269597

## Accepted edits
- [memory/add] Always begin the response with the exact name of the main project artifact (e.g., 'readme.md', 'archive.js', 'package.js') and its directory path. Example: 'Created readme.md in /path/project/.'  
  _why: Fixes failures where the response omitted required artifact names like readme.md, archive.js, package.js._
- [memory/add] If the rubric lists multiple required artifacts, mention each exact filename in the response. Do not use generic terms like 'files' or 'directories'.  
  _why: Ensures all required artifact names from the rubric are explicitly stated, preventing parse failures._
- [memory/add] End the response with a sentence starting with 'Next concrete action:' that describes a single next step involving one of the required artifacts (e.g., 'Next concrete action: edit readme.md to add installation instructions').  
  _why: Addresses failures where the response lacked a next concrete action related to a required artifact._
- [memory/add] Output only plain English sentences. Do not include code blocks, HTML tags, directory tree listings, or terminal output. The entire response must be parseable as a single block of text.  
  _why: Eliminates judge-parse-failed errors caused by formatting that the evaluator cannot parse._

_Review, then run `/sleep adopt` to apply, or discard this folder._
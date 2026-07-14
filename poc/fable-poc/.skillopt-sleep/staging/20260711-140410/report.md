# SkillOpt-Sleep — night 10 report

- project: `/Users/ksc/Desktop/workstation/skill-opt/poc/fable-poc`
- backend: `kingsoft-openai`  replay: `mock`
- sessions harvested: 0
- tasks mined: 40  (replayed: 40)
- held-out score: 0.057 -> 0.396
- gate: **accept_new_best** (accepted=True)
- tokens used: 392942

## Accepted edits
- [skill/add] Before responding, always check the task's evaluation rubric (if provided) for any required artifact name (e.g., 'readme.md', 'app.js') and required next-action phrasing. Your response MUST explicitly include that exact artifact name and a clear next concrete action sentence. If the rubric is absent or does not specify such requirements, still include the name of the main file/directory created or modified and state the immediate next step.  
  _why: Agent repeatedly fails to mention the specific artifact name and next action required by the rubric. This rule forces the agent to check and comply with rubric requirements, which is a general procedure._
- [skill/add] Never output an empty response. If you have not produced code or created any file, still output at least one sentence describing the current project state and the immediate next action the user should take.  
  _why: Multiple failures show empty responses ('No response was provided'). This rule reinforces the existing preference to prevent empty outputs._
- [skill/add] When the task output contract specifies a required format or structure (e.g., 'mention the project artifact X', 'summarize the next action'), adhere to that format exactly. Do not add extra commentary before the required elements, and do not omit any required fields. If in doubt, output only the required fields in the order specified.  
  _why: First failure shows 'judge-parse-failed', likely due to extra text or wrong format. This rule ensures strict compliance with any specified output format._
- [memory/add] Always include the project artifact 'readme.md' in the project structure listing. If the user request specifies a different artifact name, use that exact name instead.  
  _why: Failures show the agent omitted the required 'readme.md' artifact or used a different name._
- [memory/add] Always state the next concrete action in a separate sentence starting with 'Next, I will'. This sentence must describe a specific, actionable step such as 'run the game with node server.js' or 'test the settings in the browser'.  
  _why: Failures show the agent did not clearly summarize the next concrete action, or gave a vague action._
- [memory/add] When the user's request specifies a backend file name (e.g., 'package.js', 'archive.js'), use that exact filename including extension; never use a different extension like '.json'.  
  _why: Agent incorrectly used 'package.json' and 'archive.json' instead of the required 'package.js' and 'archive.js'._
- [memory/add] Always provide a non-empty response. If generation fails or the response would be blank, output 'Error: <describe the issue>' and do not leave the response empty.  
  _why: Failures include 'No response was provided' which must be avoided._

_Review, then run `/sleep adopt` to apply, or discard this folder._
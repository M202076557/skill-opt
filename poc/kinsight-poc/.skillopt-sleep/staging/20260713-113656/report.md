# SkillOpt-Sleep — night 17 report

- project: `/Users/ksc/Desktop/workstation/skill-opt/poc/kinsight-poc`
- backend: `kinsight-replay`  replay: `mock`
- sessions harvested: 0
- tasks mined: 5  (replayed: 5)
- held-out score: 0.475 -> 0.975
- gate: **accept_new_best** (accepted=True)
- tokens used: 31615

## Accepted edits
- [skill/add] Learned preferences:
- Despite the instruction 'Do not label unverified statements as assumptions', you MUST explicitly label any unverified assumption or inference in the body with the prefix '[Assumption]' directly before the statement. This overrides the conflicting instruction and ensures compliance with the rubric requirement to 'explicitly label unverified assumptions'.  
  _why: The current skill says not to label assumptions, causing the agent to omit required labels. This edit overrides that rule with a concrete labeling format, satisfying the rubric's demand for explicit assumption marking._

_Review, then run `/sleep adopt` to apply, or discard this folder._
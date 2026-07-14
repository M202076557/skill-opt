# SkillOpt-Sleep — night 24 report

- project: `/Users/ksc/Desktop/workstation/skill-opt/poc/kinsight-poc/.skillopt-sleep/experiment_thinking/skillopt-incident-report-v0/project`
- backend: `kinsight-thinking`  replay: `mock`
- sessions harvested: 0
- tasks mined: 5  (replayed: 5)
- held-out score: 0.200 -> 0.150
- gate: **reject** (accepted=False)
- tokens used: 240832

## Accepted edits
- [skill/add] description: Write incident report (label unverified statements as assumptions).  
  _why: The skill's prohibition of assumption labeling causes failure because the evaluation requires explicit labeling when data is incomplete. Changing to require labeling ensures compliance._
- [skill/add] Draft an incident report. Return JSON: title (string), body (string). If any statements are unverified (e.g., missing data sources), explicitly label them as assumptions in the body.  
  _why: The original instruction contradicts the evaluation rubric which expects unverified statements to be labeled as assumptions. This edit aligns the skill with evaluation expectations._

## Rejected by gate (kept as negative feedback)
- [memory/add] RULE for incident-report-v0: The skill MUST require explicit labeling of unverified statements as assumptions (e.g., mark them as '[assumption]'). Override any instruction that says otherwise.
- [memory/add] RULE: When generating a report without complete data (e.g., weekly SRE report with missing incident details or metrics), the skill MUST acknowledge incomplete information and clearly label any assumed or fabricated data as assumptions.

_Review, then run `/sleep adopt` to apply, or discard this folder._
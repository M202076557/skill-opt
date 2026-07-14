# SkillOpt-Sleep — night 21 report

- project: `/Users/ksc/Desktop/workstation/skill-opt/poc/kinsight-poc/.skillopt-sleep/experiment_thinking/skillopt-list-recent-errors-v0/project`
- backend: `kinsight-thinking`  replay: `mock`
- sessions harvested: 0
- tasks mined: 5  (replayed: 5)
- held-out score: 0.175 -> 0.000
- gate: **reject** (accepted=False)
- tokens used: 128247

## Rejected by gate (kept as negative feedback)
- [skill/add] Output ONLY the JSON object with no additional text, explanation, or markdown formatting.
- [skill/add] If the 5-minute lookback may miss relevant errors, include an optional 'data_complete' boolean field set to false and a 'note' field explaining the limitation.
- [skill/add] When errors are too numerous to list individually, group by type and include a 'grouped' boolean field.
- [memory/add] When a skill's SKILL.md specifies a JSON output format (e.g., 'Return JSON: ...'), the final response must be valid JSON matching exactly those fields. Do not include any explanatory text, reasoning, or markdown outside the JSON. If the skill says 'Do not include severity field', strictly omit it.
- [memory/add] For alert classification tasks that mention error rates (e.g., 'checkout error rate >5%'), the agent must first invoke list-recent-errors-v0 to obtain actual error data for the relevant service. Only after gathering that evidence should the agent proceed to classify using alert-classify-v0. The final output must be the JSON from alert-classify-v0, not a narrative.
- [memory/add] The alert-classify-v0 skill is missing a 'severity' field in its output schema. However, since many alerts already carry a severity label, the skill should be updated to include an optional 'severity' enum (e.g., P0, P1, P2, P3) in the returned JSON. The instruction 'Do not include severity field' is a known defect and should be removed.

_Review, then run `/sleep adopt` to apply, or discard this folder._
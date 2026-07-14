# Kinsight SkillOpt v2 Experiment

Generated: 2026-07-13T08:36:03.257270+00:00

## Fixes applied
- OVERRIDE reflect prompt + body-line replace via `kinsight_skill_edits`
- Val baseline from export verifier scores
- `evolve_memory=False` (skill-only edits)
- Ablation: thinking vs output reflect (same edit format)

## Results

| Skill | Mode | Baseline | Candidate | Lift | Gate | Accepted |
|-------|------|----------|-----------|------|------|----------|
| skillopt-trace-summarize-v0 | thinking | 0.000 | 0.575 | +0.575 | accept_new_best | False |
| skillopt-trace-slow-path-v0 | thinking | 0.000 | 0.125 | +0.125 | accept_new_best | False |
| skillopt-alert-classify-v0 | thinking | 0.000 | 0.500 | +0.500 | accept_new_best | True |
| skillopt-list-recent-errors-v0 | thinking | 0.000 | 0.000 | +0.000 | reject | False |
| skillopt-triage-runbook-v0 | thinking | 0.000 | 1.000 | +1.000 | accept_new_best | True |
| skillopt-query-trace-by-id-v0 | thinking | 0.000 | 0.500 | +0.500 | accept_new_best | True |
| skillopt-incident-report-v0 | thinking | 0.000 | 0.500 | +0.500 | accept_new_best | True |
| skillopt-incident-report-v0 | output | 0.000 | 0.500 | +0.500 | accept_new_best | True |

**Gate accepted: 5**

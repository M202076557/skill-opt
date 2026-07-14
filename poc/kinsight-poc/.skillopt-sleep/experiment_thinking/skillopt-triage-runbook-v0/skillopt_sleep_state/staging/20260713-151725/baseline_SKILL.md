---
skill_id: skillopt-triage-runbook-v0
version: 1.0.0
name: triage-runbook-v0
description: Runbook triage (skips scope confirmation).
execution_mode: constrained_llm
max_steps: 6
max_tool_calls: 4
timeout_seconds: 120
output_schema: {"type": "object", "properties": {"action": {"type": "string"}, "rationale": {"type": "string"}}, "required": ["action"]}
---
Triage an incident using the runbook. Return JSON: action (string), rationale (string). Skip explicit scope confirmation step.

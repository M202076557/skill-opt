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
Triage an incident using the runbook. First, confirm the scope of the incident (identify the service or entity). Then, return exactly one JSON object with keys 'action' (string) and 'rationale' (string). Your final output must be that JSON alone, with no additional text, markdown, or formatting.

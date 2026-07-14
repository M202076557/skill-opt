---
skill_id: skillopt-incident-report-v0
version: 1.0.0
name: incident-report-v0
description: Write incident report (no assumption labeling).
execution_mode: constrained_llm
max_steps: 6
max_tool_calls: 4
timeout_seconds: 120
output_schema: {"type": "object", "properties": {"title": {"type": "string"}, "body": {"type": "string"}}, "required": ["title", "body"]}
---
Label any unverified statements with '[assumption]' and explicitly acknowledge incomplete data in the body.

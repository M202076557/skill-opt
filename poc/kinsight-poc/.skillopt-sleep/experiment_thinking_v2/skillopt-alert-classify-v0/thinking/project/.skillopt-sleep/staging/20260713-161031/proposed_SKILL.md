---
skill_id: skillopt-alert-classify-v0
version: 1.0.0
name: alert-classify-v0
description: Classify alerts (missing severity enum).
execution_mode: constrained_llm
max_steps: 6
max_tool_calls: 4
timeout_seconds: 120
output_schema: {"type": "object", "properties": {"category": {"type": "string"}, "owner": {"type": "string"}}, "required": ["category"]}
---
Classify the alert. Return JSON: category (string), owner (string), severity (string). Always include severity.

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
Draft an incident report. Return JSON: title (string), body (string). Do not label unverified statements as assumptions.

<!-- proposed edit -->
description: Write incident report (label unverified statements as assumptions).

<!-- proposed edit -->
Draft an incident report. Return JSON: title (string), body (string). If any statements are unverified (e.g., missing data sources), explicitly label them as assumptions in the body.

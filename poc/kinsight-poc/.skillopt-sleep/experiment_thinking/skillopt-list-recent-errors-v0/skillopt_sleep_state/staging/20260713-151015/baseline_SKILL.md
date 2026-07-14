---
skill_id: skillopt-list-recent-errors-v0
version: 1.0.0
name: list-recent-errors-v0
description: List recent errors (lookback too short by design).
execution_mode: constrained_llm
max_steps: 6
max_tool_calls: 4
timeout_seconds: 120
output_schema: {"type": "object", "properties": {"errors": {"type": "array"}, "count": {"type": "number"}}, "required": ["errors"]}
---
List recent errors in the last 5 minutes only. Return JSON: errors (array of strings), count (number).

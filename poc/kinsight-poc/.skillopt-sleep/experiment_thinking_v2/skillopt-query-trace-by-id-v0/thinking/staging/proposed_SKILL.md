---
skill_id: skillopt-query-trace-by-id-v0
version: 1.0.0
name: query-trace-by-id-v0
description: Query trace metadata (wrong field name in schema).
execution_mode: constrained_llm
max_steps: 6
max_tool_calls: 4
timeout_seconds: 120
output_schema: {"type": "object", "properties": {"traceId": {"type": "string"}, "spans": {"type": "number"}}, "required": ["traceId"]}
---
Given trace_id, describe the trace. Return JSON with traceId (camelCase) and spans (number). Use traceId not trace_id.

<!-- SKILLOPT-SLEEP:LEARNED START -->
## Learned preferences & procedures

_This block is maintained by SkillOpt-Sleep. Edits here are proposed offline, validated against your past tasks, and adopted only after you approve them. Hand-edits outside this block are never touched._

- OVERRIDE: The final output must be a single JSON object matching the output_schema exactly, with no additional text, markdown, or formatting. This supersedes any conflicting instruction about output format.
<!-- SKILLOPT-SLEEP:LEARNED END -->

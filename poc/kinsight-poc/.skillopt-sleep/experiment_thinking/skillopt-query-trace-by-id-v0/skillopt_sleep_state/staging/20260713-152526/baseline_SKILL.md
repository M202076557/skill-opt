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

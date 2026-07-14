---
skill_id: skillopt-trace-slow-path-v0
version: 1.0.0
name: trace-slow-path-v0
description: Find slow spans (missing P99 guidance).
execution_mode: constrained_llm
max_steps: 6
max_tool_calls: 4
timeout_seconds: 120
output_schema: {"type": "object", "properties": {"slow_spans": {"type": "array"}, "avg_ms": {"type": "number"}}, "required": ["slow_spans"]}
---
Analyze trace latency. Return JSON: slow_spans (array of {name,duration_ms}), avg_ms (number). Do not separate P99 from average.

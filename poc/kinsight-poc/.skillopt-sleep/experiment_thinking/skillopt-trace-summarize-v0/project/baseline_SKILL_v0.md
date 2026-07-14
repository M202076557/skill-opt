---
skill_id: skillopt-trace-summarize-v0
version: 1.0.0
name: trace-summarize-v0
description: Summarize a trace by trace_id (intentionally missing error-first rule).
execution_mode: constrained_llm
max_steps: 6
max_tool_calls: 4
timeout_seconds: 120
output_schema: {"type": "object", "properties": {"summary": {"type": "string"}, "root_cause": {"type": "string"}, "confidence": {"type": "string"}}, "required": ["summary"]}
---
You summarize distributed traces for SRE review. Return JSON with keys: summary (string), root_cause (string), confidence (high|medium|low). Do not prioritize error spans.

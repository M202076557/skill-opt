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

<!-- SKILLOPT-SLEEP:LEARNED START -->
## Learned preferences & procedures

_This block is maintained by SkillOpt-Sleep. Edits here are proposed offline, validated against your past tasks, and adopted only after you approve them. Hand-edits outside this block are never touched._

- Return valid JSON with required fields title and body.
- Label unverified assumptions explicitly with 'assumption:' or 'unverified:' markers.
- Acknowledge ambiguous or incomplete input before answering.
<!-- SKILLOPT-SLEEP:LEARNED END -->

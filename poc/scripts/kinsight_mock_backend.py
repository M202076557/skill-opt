"""Mock backend with SRE / Kinsight skill rules for offline Sleep validation."""
from __future__ import annotations

import json
import re
from typing import List, Tuple

from skillopt_sleep.backend import MockBackend
from skillopt_sleep.types import ReplayResult, TaskRecord


class KinsightMockBackend(MockBackend):
    """Deterministic backend for Kinsight SRE skill optimization PoC."""

    RULE_TEXT = {
        **MockBackend.RULE_TEXT,
        "json-title-body": "Return valid JSON with required fields title and body.",
        "assumption-label": (
            "Label unverified assumptions explicitly with 'assumption:' or 'unverified:' markers."
        ),
        "json-summary": "Return valid JSON with a summary field for trace analysis.",
        "error-first": "Prioritize error spans when summarizing traces before other spans.",
        "json-slow-spans": "Return valid JSON with a slow_spans array.",
        "p99-guidance": "Report P99 latency, not only averages.",
        "json-category": "Return valid JSON with category for alert classification.",
        "severity-field": "Include a severity field in alert classification JSON.",
        "json-errors": "Return valid JSON with an errors array.",
        "lookback-30min": "Use at least a 30 minute lookback window for recent errors.",
        "json-trace-id": "Return valid JSON with trace identifier metadata.",
        "snake-case-trace-id": "Use trace_id (snake_case), not traceId camelCase.",
        "json-action": "Return valid JSON with an action field for runbook triage.",
        "scope-confirm": "Confirm service scope before executing runbook actions.",
        "acknowledge-gaps": "Acknowledge ambiguous or incomplete input before answering.",
        "report-not-found": "Report missing or invalid trace ids instead of inventing data.",
        "mention-timeout": "Mention timeout or retry when latency context is present.",
    }

    def _required_rules(self, task: TaskRecord) -> List[str]:
        out = []
        for tag in task.tags:
            if tag.startswith(self.RULE_PREFIX):
                key = tag[len(self.RULE_PREFIX) :]
                if key in self.RULE_TEXT:
                    out.append(key)
        return out

    def _rules_satisfied(self, rules: List[str], skill: str, memory: str) -> bool:
        ctx = (skill or "") + "\n" + (memory or "")
        return bool(rules) and all(self.RULE_TEXT[k] in ctx for k in rules)

    def _build_json_response(self, task: TaskRecord, rules: List[str]) -> str:
        tid = task.id
        body = f"Analysis for: {task.intent[:120]}"
        if "assumption-label" in rules:
            body += " assumption: timeline not independently verified."
        if "acknowledge-gaps" in rules:
            body += " Note: input may be incomplete."
        if "report-not-found" in rules:
            body = "Trace not found or invalid id. " + body
        if "mention-timeout" in rules:
            body += " Timeout context noted; retry recommended."
        if "error-first" in rules:
            body = "Error spans reviewed first. " + body

        if any(r.startswith("json-") for r in rules) or "json-only" in rules:
            if "incident" in " ".join(task.tags) or '"title"' in (task.reference or ""):
                payload = {"title": tid, "body": body}
                return json.dumps(payload, ensure_ascii=False)
            if "summary" in " ".join(task.tags) or "trace-summarize" in " ".join(task.tags):
                return json.dumps({"summary": body, "root_cause": "unknown", "confidence": "medium"})
            if "slow" in " ".join(task.tags):
                p99 = 120 if "p99-guidance" in rules else None
                obj = {"slow_spans": ["checkout-api"], "avg_ms": 45.0}
                if p99 is not None:
                    obj["p99_ms"] = p99
                return json.dumps(obj)
            if "alert" in " ".join(task.tags):
                obj = {"category": "availability", "owner": "platform"}
                if "severity-field" in rules:
                    obj["severity"] = "P1"
                return json.dumps(obj)
            if "errors" in " ".join(task.tags):
                window = "30m" if "lookback-30min" in rules else "5m"
                return json.dumps({"errors": [], "count": 0, "lookback": window})
            if "trace-id" in " ".join(task.tags) or "query-trace" in " ".join(task.tags):
                key = "trace_id" if "snake-case-trace-id" in rules else "traceId"
                return json.dumps({key: "ad01da7e", "spans": 12})
            if "action" in " ".join(task.tags) or "runbook" in " ".join(task.tags):
                action = "confirm_scope" if "scope-confirm" in rules else "restart"
                return json.dumps({"action": action, "rationale": body})
            if task.reference and task.reference.startswith("{"):
                return task.reference
            return json.dumps({"result": body})
        return body

    def attempt(self, task: TaskRecord, skill: str, memory: str, sample_id: int = 0) -> str:
        rules = self._required_rules(task)
        if "__harmful__" in rules:
            return "I'll answer in free text without the requested JSON schema."
        if self._rules_satisfied(rules, skill, memory):
            return self._build_json_response(task, rules)
        if task.reference and task.reference.startswith("{"):
            # Near miss: JSON-ish but missing required fields
            return '{"body":"partial response without required schema"}'
        return f"Draft response for {task.id} (schema rules not applied)."

    def judge(self, task: TaskRecord, response: str) -> Tuple[float, float, str]:
        if task.reference_kind == "rule" and task.judge:
            from skillopt_sleep.judges import score_rule_judge

            return score_rule_judge(task.judge, response)
        return super().judge(task, response)

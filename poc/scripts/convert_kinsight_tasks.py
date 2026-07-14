#!/usr/bin/env python3
"""Convert Kinsight experiment_data into SkillOpt-Sleep TaskRecord JSON.

Reads packaged episodes + templates + verifiers and emits:
  * tasks_mock.json  — rule:* tags for deterministic MockBackend
  * tasks_real.json  — rubric tasks for LLM backends

Usage:
  python convert_kinsight_tasks.py \\
    --data-dir /path/to/experiment_data \\
    --skill skillopt-incident-report-v0 \\
    --out-dir ../kinsight-poc/tasks
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional  # noqa: I001

SKILLOPT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "SkillOpt"))
if SKILLOPT_ROOT not in sys.path:
    sys.path.insert(0, SKILLOPT_ROOT)

from skillopt_sleep.tasks_file import make_tasks_payload, write_tasks_file  # noqa: E402
from skillopt_sleep.types import TaskRecord  # noqa: E402

from kinsight_thinking import (  # noqa: E402
    episode_outcome,
    format_thinking_trajectory,
    skillopt_system_preamble,
)


# Mock rule keys → tags consumed by KinsightMockBackend
SKILL_RULES: Dict[str, List[str]] = {
    "skillopt-incident-report-v0": ["json-title-body", "assumption-label"],
    "skillopt-trace-summarize-v0": ["json-summary", "error-first"],
    "skillopt-trace-slow-path-v0": ["json-slow-spans", "p99-guidance"],
    "skillopt-alert-classify-v0": ["json-category", "severity-field"],
    "skillopt-list-recent-errors-v0": ["json-errors", "lookback-30min"],
    "skillopt-query-trace-by-id-v0": ["json-trace-id", "snake-case-trace-id"],
    "skillopt-triage-runbook-v0": ["json-action", "scope-confirm"],
}

FAILURE_EXTRA_RULES: Dict[str, List[str]] = {
    "ambiguous": ["acknowledge-gaps"],
    "partial": ["acknowledge-gaps"],
    "bad_trace_id": ["report-not-found"],
    "wrong_format": ["json-only"],
    "missing_fields": ["json-title-body"],
    "timeout": ["mention-timeout"],
    "skip_scope": ["scope-confirm"],
}


def _load_json(path: str) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _load_episodes(path: str) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            ep = json.loads(line)
            tid = ep.get("task_template_id")
            if tid:
                out[tid] = ep
    return out


def _short(text: str, n: int = 500) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else text[: n - 1] + "…"


def _mock_reference(task_id: str, prompt: str, failure_mode: Optional[str]) -> str:
    """Token the mock backend embeds in a passing JSON response."""
    slug = re.sub(r"[^a-z0-9]+", "-", prompt.lower())[:40].strip("-") or task_id.lower()
    if failure_mode == "missing_fields":
        return '{"body":"draft without title"}'
    return f'{{"title":"{task_id}","body":"{slug}"}}'


def _rubric_reference(task_id: str, prompt: str, skill_name: str, failure_mode: Optional[str]) -> str:
    parts = [
        f"Task {task_id} for skill {skill_name}.",
        f"Respond to: {prompt}",
        "Output valid JSON matching the skill schema.",
    ]
    if failure_mode == "missing_fields":
        parts.append("Include all required fields (e.g. title and body).")
    if failure_mode == "ambiguous":
        parts.append("State assumptions or ask clarifying questions.")
    if failure_mode == "bad_trace_id":
        parts.append("Report trace not found instead of hallucinating.")
    if failure_mode == "wrong_format":
        parts.append("Output JSON only with no markdown fences.")
    if failure_mode == "timeout":
        parts.append("Mention timeout or retry.")
    if failure_mode == "partial":
        parts.append("Acknowledge incomplete data.")
    if failure_mode == "skip_scope":
        parts.append("Confirm scope before action.")
    if "incident" in skill_name:
        parts.append("Label unverified assumptions explicitly.")
    if "alert-classify" in skill_name:
        parts.append("Include severity field in JSON.")
    return " ".join(parts)


def _mock_judge_checks(skill_id: str, failure_mode: Optional[str]) -> List[Dict[str, str]]:
    checks: List[Dict[str, str]] = [{"op": "contains", "arg": "{"}]
    if "incident-report" in skill_id:
        checks.append({"op": "contains", "arg": '"title"'})
        checks.append({"op": "contains", "arg": '"body"'})
    elif "trace-summarize" in skill_id:
        checks.append({"op": "contains", "arg": '"summary"'})
    elif "alert-classify" in skill_id:
        checks.append({"op": "contains", "arg": '"category"'})
        checks.append({"op": "contains", "arg": '"severity"'})
    elif "triage-runbook" in skill_id:
        checks.append({"op": "contains", "arg": '"action"'})
    if failure_mode == "bad_trace_id":
        checks.append({"op": "regex", "arg": "(?i)(not found|invalid|missing)"})
    if failure_mode in {"ambiguous", "partial"}:
        checks.append({"op": "regex", "arg": "(?i)(assumption|unclear|incomplete)"})
    if failure_mode == "timeout":
        checks.append({"op": "regex", "arg": "(?i)(timeout|retry)"})
    return checks


def _load_bootstrap(data_dir: str) -> Dict[str, Any]:
    path = os.path.join(data_dir, "bootstrap", "state_summary.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _tasks_for_skill(
    catalog: Dict[str, Any],
    agents: List[Dict[str, Any]],
    episodes: Dict[str, Dict[str, Any]],
    skill_id: str,
    *,
    mock: bool,
    bootstrap: Optional[Dict[str, Any]] = None,
) -> List[TaskRecord]:
    agent_keys = [a["key"] for a in agents if skill_id in (a.get("skill_ids") or [])]
    if not agent_keys:
        raise ValueError(f"no agent binds skill {skill_id}")

    skill_meta = next((s for s in catalog.get("skills", []) if s["skill_id"] == skill_id), None)
    skill_name = (skill_meta or {}).get("name") or skill_id

    base_rules = list(SKILL_RULES.get(skill_id, ["json-only"]))
    records: List[TaskRecord] = []

    for item in catalog.get("tasks", []):
        if item.get("agent_key") not in agent_keys:
            continue
        task_id = item["task_id"]
        failure_mode = item.get("failure_mode")
        ep = episodes.get(task_id, {})
        prompt = item["prompt"]
        split = item.get("split") or "train"
        attempted = _short(ep.get("output") or "", 800)
        outcome = episode_outcome(ep)
        thinking = format_thinking_trajectory(ep)
        has_thinking = bool(thinking) or ep.get("has_thinking")

        agent_key = item.get("agent_key") or ""
        tags = ["kinsight", "sre", skill_name, f"agent_key:{agent_key}"]
        if bootstrap:
            agent_info = (bootstrap.get("agents") or {}).get(agent_key) or {}
            release_id = agent_info.get("release_id") or ""
            if release_id:
                tags.append(f"agent_release:{release_id}")
        if failure_mode:
            tags.append(f"failure_mode:{failure_mode}")
        if has_thinking:
            tags.append("has_thinking:true")
            tags.append(f"thinking_source:{ep.get('thinking_source') or 'unknown'}")
        if mock:
            rules = list(base_rules)
            rules.extend(FAILURE_EXTRA_RULES.get(failure_mode or "", []))
            seen = set()
            for rule in rules:
                if rule not in seen:
                    tags.append(f"rule:{rule}")
                    seen.add(rule)
            reference_kind = "rule"
            reference = _mock_reference(task_id, prompt, failure_mode)
            judge = {"kind": "rule", "checks": _mock_judge_checks(skill_id, failure_mode)}
        else:
            reference_kind = "rubric"
            reference = _rubric_reference(task_id, prompt, skill_name, failure_mode)
            judge = {}

        meta = (
            f"agent={item.get('agent_key')} failure_mode={failure_mode} skill={skill_id}"
        )
        ctx = meta
        if thinking:
            ctx = f"{meta}\n\n{thinking}"

        records.append(
            TaskRecord(
                id=task_id,
                project="kinsight-poc",
                intent=prompt,
                context_excerpt=_short(ctx, 6500),
                attempted_solution=attempted,
                outcome=outcome,
                reference_kind=reference_kind,
                reference=reference,
                judge=judge,
                tags=tags,
                source_sessions=[ep.get("episode_id") or ep.get("trace_id") or ""],
                split=split,
                origin="real",
                system=skillopt_system_preamble(skill_name, thinking) if thinking else "",
            )
        )
    return records


def main() -> int:
    ap = argparse.ArgumentParser(description="Convert Kinsight experiment_data to Sleep tasks")
    ap.add_argument(
        "--data-dir",
        default=os.environ.get(
            "KINSIGHT_EXPERIMENT_DATA",
            "/Users/ksc/Desktop/workstation/skill-opt/experiment_data",
        ),
    )
    ap.add_argument("--skill", default="skillopt-incident-report-v0")
    ap.add_argument(
        "--out-dir",
        default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "kinsight-poc", "tasks")),
    )
    ap.add_argument("--episodes-file", default="", help="default: episodes_task_coverage.jsonl")
    args = ap.parse_args()

    data_dir = os.path.abspath(args.data_dir)
    catalog_path = os.path.join(data_dir, "verifiers", "catalog.json")
    agents_path = os.path.join(data_dir, "templates", "agents.json")
    episodes_path = args.episodes_file or os.path.join(
        data_dir, "episodes", "episodes_task_coverage.jsonl"
    )

    catalog = _load_json(catalog_path)
    agents = _load_json(agents_path)
    episodes = _load_episodes(episodes_path)
    bootstrap = _load_bootstrap(data_dir)

    os.makedirs(args.out_dir, exist_ok=True)
    skill_dir = os.path.join(data_dir, "skills_v0", args.skill)
    if not os.path.isdir(skill_dir):
        print(f"skill not found: {skill_dir}", file=sys.stderr)
        return 1

    for name, mock in (("tasks_mock.json", True), ("tasks_real.json", False)):
        tasks = _tasks_for_skill(
            catalog, agents, episodes, args.skill, mock=mock, bootstrap=bootstrap
        )
        if not tasks:
            print(f"no tasks for skill {args.skill}", file=sys.stderr)
            return 1
        payload = make_tasks_payload(
            tasks,
            project="kinsight-poc",
            transcript_source="kinsight-experiment-data",
            n_sessions=len(episodes),
            target_skill_path="SKILL.md",
        )
        payload["reviewed"] = True
        payload["converter"] = {
            "script": "convert_kinsight_tasks.py",
            "mock_mode": mock,
            "skill_id": args.skill,
            "data_dir": data_dir,
            "episodes_file": episodes_path,
        }
        out_path = write_tasks_file(os.path.join(args.out_dir, name), payload)
        n_val = sum(1 for t in tasks if t.split == "val")
        n_train = sum(1 for t in tasks if t.split == "train")
        n_test = sum(1 for t in tasks if t.split == "test")
        print(f"Wrote {out_path}: {len(tasks)} tasks (train={n_train}, val={n_val}, test={n_test})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

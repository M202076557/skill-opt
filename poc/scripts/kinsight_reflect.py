"""Shared Kinsight reflect: OVERRIDE rules + body-line replace edits."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from skillopt_sleep.types import EditRecord, ReplayResult, TaskRecord

_YAML_FIELD = re.compile(
    r"^(skill_id|version|name|description|execution_mode|max_steps|max_tool_calls|"
    r"timeout_seconds|output_schema)\s*:",
    re.I,
)


def thinking_from_task(task: TaskRecord) -> str:
    if task.system and "[step " in task.system:
        m = re.search(
            r"# Historical thinking trajectory.*?\n(.*)",
            task.system,
            re.DOTALL,
        )
        if m:
            return m.group(1).strip()[:6000]
    if task.context_excerpt and "[step " in task.context_excerpt:
        return task.context_excerpt.strip()[:6000]
    return ""


def _fail_block(
    task: TaskRecord,
    result: ReplayResult,
    *,
    include_thinking: bool,
) -> str:
    lines = [
        f"## Task {task.id} ({task.split})",
        f"wanted: {task.intent[:240]}",
    ]
    if include_thinking:
        thinking = thinking_from_task(task)
        if thinking:
            lines.append(f"thinking_trace:\n{thinking[:3500]}")
    lines.append(
        f"final_output: {(result.response or task.attempted_solution or '')[:800]}"
    )
    lines.append(
        f"why_wrong: {(result.fail_reason or result.judge_rationale or '')[:300]}"
    )
    if include_thinking:
        lines.append(
            "classify: SKILL_DEFECT if the skill rule/schema is wrong or missing; "
            "EXECUTION_LAPSE if the skill already states the fix but the trace ignored it."
        )
    return "\n".join(lines)


def build_reflect_prompt(
    *,
    failures: List[Tuple[TaskRecord, ReplayResult]],
    skill: str,
    edit_budget: int,
    include_thinking: bool,
) -> str:
    fail_blocks = [
        _fail_block(t, r, include_thinking=include_thinking) for t, r in failures[:6]
    ]
    thinking_note = (
        "Use thinking_trace to separate SKILL_DEFECT vs EXECUTION_LAPSE. "
        "Only edit on SKILL_DEFECT.\n"
        if include_thinking
        else ""
    )
    return (
        "You are SkillOpt's optimizer for Kinsight SRE skills.\n"
        f"Propose at most {edit_budget} edits to the SKILL document ONLY (never memory).\n"
        f"{thinking_note}"
        "EDIT FORMAT (mandatory):\n"
        "1. Conflicting line in skill BODY (after YAML frontmatter): use REPLACE\n"
        '   {"op":"replace","anchor":"<exact line from # Current skill>","content":"<fixed line>","rationale":"..."}\n'
        "2. Override without deleting the old line: use ADD with OVERRIDE prefix\n"
        '   {"op":"add","content":"OVERRIDE: <concrete rule>. This supersedes any conflicting instruction about <topic>.","anchor":"","rationale":"..."}\n'
        "3. NEVER mimic YAML frontmatter (description:, skill_id:, output_schema:).\n"
        "4. NEVER add a duplicate of the whole skill body.\n"
        "5. Be concrete: quote thresholds, field names, JSON keys from failures.\n"
        'Return ONLY a JSON array: [{"op":"add|replace","content":"...","anchor":"...","rationale":"..."}]\n\n'
        f"# Current skill\n{skill}\n\n"
        f"# Failures\n" + "\n\n".join(fail_blocks)
    )


def normalize_kinsight_edits(
    edits: List[EditRecord],
    skill: str,
) -> List[EditRecord]:
    """Drop YAML-mimic adds; ensure OVERRIDE prefix on skill adds without anchor."""
    out: List[EditRecord] = []
    body = skill
    if "---" in skill:
        parts = skill.split("---", 2)
        if len(parts) >= 3:
            body = parts[2]
    for e in edits:
        content = (e.content or "").strip()
        if not content:
            continue
        op = (e.op or "add").lower()
        anchor = (e.anchor or "").strip()
        # Drop frontmatter mimic
        if op == "add" and not anchor and _YAML_FIELD.match(content):
            continue
        if op == "add" and not anchor and content in body:
            continue
        if op == "add" and not anchor and not content.upper().startswith("OVERRIDE:"):
            # If content looks like a full body line replacement, try as replace
            for line in body.splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if any(
                    bad in content.lower()
                    for bad in ("do not label", "do not include", "skip explicit")
                ) and any(
                    good in content.lower()
                    for good in ("label", "include", "confirm", "must")
                ):
                    out.append(
                        EditRecord(
                            target="skill",
                            op="replace",
                            content=content,
                            anchor=line,
                            rationale=e.rationale,
                        )
                    )
                    break
            else:
                content = f"OVERRIDE: {content}"
                out.append(
                    EditRecord(
                        target=e.target or "skill",
                        op="add",
                        content=content,
                        anchor=anchor,
                        rationale=e.rationale,
                    )
                )
            continue
        out.append(
            EditRecord(
                target=e.target or "skill",
                op=op,
                content=content,
                anchor=anchor,
                rationale=e.rationale,
            )
        )
    return out[:8]


def parse_reflect_response(
    raw: str,
    *,
    skill: str,
    edit_budget: int,
) -> List[EditRecord]:
    if not raw:
        return []
    try:
        from skillopt_sleep.backend import _extract_json

        arr = _extract_json(raw, "array")
    except Exception:
        arr = None
    if not isinstance(arr, list):
        return []
    edits: List[EditRecord] = []
    ctx = skill or ""
    for item in arr[:edit_budget]:
        if not isinstance(item, dict):
            continue
        content = str(item.get("content") or "").strip()
        if not content or content in ctx:
            continue
        edits.append(
            EditRecord(
                target="skill",
                op=str(item.get("op") or "add"),
                content=content,
                anchor=str(item.get("anchor") or ""),
                rationale=str(item.get("rationale") or "")[:400],
            )
        )
    return normalize_kinsight_edits(edits, skill)


def reflect_kinsight(
    backend: Any,
    failures: List[Tuple[TaskRecord, ReplayResult]],
    successes,
    skill: str,
    memory: str,
    *,
    edit_budget: int,
    evolve_skill: bool,
    evolve_memory: bool,
    include_thinking: bool,
) -> List[EditRecord]:
    if not failures or not evolve_skill:
        return []
    prompt = build_reflect_prompt(
        failures=failures,
        skill=skill,
        edit_budget=edit_budget,
        include_thinking=include_thinking,
    )
    raw = backend._call(prompt, max_tokens=1500)
    backend.last_reflect_raw = raw or ""
    return parse_reflect_response(raw, skill=skill, edit_budget=edit_budget)

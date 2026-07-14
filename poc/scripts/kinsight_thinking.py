"""Format Kinsight episode thinking for SkillOpt-style reflect."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List


def format_thinking_trajectory(
    episode: Dict[str, Any],
    *,
    max_steps: int = 10,
    max_chars: int = 6000,
) -> str:
    """Format thinking_steps / reasoning_content like SkillOpt fmt_trajectory."""
    lines: List[str] = []
    steps = episode.get("thinking_steps") or []
    if steps:
        for item in steps[:max_steps]:
            if not isinstance(item, dict):
                continue
            step = item.get("step", "?")
            reasoning = (item.get("reasoning") or "").strip()
            action = (item.get("action") or "").strip()
            feedback = (item.get("env_feedback") or "").strip()
            if reasoning:
                lines.append(f"[step {step} think] {reasoning[:1200]}")
            if action:
                lines.append(f"[step {step} action] {action[:500]}")
            if feedback:
                lines.append(f"[step {step} obs] {feedback[:500]}")
    else:
        rc = (episode.get("reasoning_content") or "").strip()
        if rc:
            lines.append(f"[reasoning] {rc[:3000]}")
    traj = episode.get("trajectory")
    if isinstance(traj, list) and not steps:
        for i, item in enumerate(traj[:max_steps], 1):
            if not isinstance(item, dict):
                continue
            r = (item.get("reasoning") or item.get("think") or "").strip()
            a = (item.get("action") or "").strip()
            o = (item.get("env_feedback") or item.get("obs") or "").strip()
            if r:
                lines.append(f"[step {i} think] {r[:1200]}")
            if a:
                lines.append(f"[step {i} action] {a[:500]}")
            if o:
                lines.append(f"[step {i} obs] {o[:500]}")
    text = "\n".join(lines)
    if len(text) > max_chars:
        text = text[: max_chars - 1] + "…"
    return text


def episode_outcome(episode: Dict[str, Any], *, pass_threshold: float = 0.8) -> str:
    vs = episode.get("verifier_score") or {}
    total = vs.get("total")
    if total is not None:
        return "success" if float(total) >= pass_threshold else "fail"
    if episode.get("output"):
        return "mixed"
    return "unknown"


def skillopt_system_preamble(skill_name: str, thinking_block: str) -> str:
    """System framing for replay; carries thinking contract for reflect."""
    return (
        f"You are an SRE agent using skill `{skill_name}`.\n"
        "Follow the skill document. Return structured JSON when required.\n\n"
        "# Historical thinking trajectory (from a prior run on this task)\n"
        f"{thinking_block}\n"
        if thinking_block
        else f"You are an SRE agent using skill `{skill_name}`.\n"
    )

#!/usr/bin/env python3
"""Convert Glint Fable-5 pi-traces into SkillOpt-Sleep TaskRecord JSON.

Outputs two task files:
  * tasks_mock.json  — includes rule:* tags for deterministic MockBackend PoC
  * tasks_real.json  — rubric-style tasks for real LLM backends (KSCC/OpenAI)

Usage:
  python convert_fable_traces.py \
    --input ../Fable-5-traces/pi-traces \
    --out-dir ../fable-poc/tasks \
    --limit 40
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

# SkillOpt types (repo-local)
SKILLOPT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "SkillOpt"))
if SKILLOPT_ROOT not in sys.path:
    sys.path.insert(0, SKILLOPT_ROOT)

from skillopt_sleep.mine import assign_splits  # noqa: E402
from skillopt_sleep.tasks_file import make_tasks_payload, write_tasks_file  # noqa: E402
from skillopt_sleep.types import TaskRecord  # noqa: E402


USER_LINE_RE = re.compile(r"(?m)^USER:\s*(.+)$")
ASSISTANT_LINE_RE = re.compile(r"(?m)^ASSISTANT(?:\s*\([^)]*\))?:\s*(.+)$")
TOOL_ERROR_RE = re.compile(
    r"(?i)(error|failed|traceback|exception|not found|permission denied|command not found)"
)
NOISE_PREFIXES = (
    "<local-command",
    "<command-name>",
    "<command-message>",
    "<command-args>",
    "Caveat:",
)


def _short(text: str, n: int = 600) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else text[: n - 1] + "…"


def _is_noise_user_line(line: str) -> bool:
    s = line.strip()
    if not s or len(s) < 12:
        return True
    low = s.lower()
    if any(low.startswith(p.lower()) for p in NOISE_PREFIXES):
        return True
    if s.startswith("/model") or s.startswith("/"):
        return True
    return False


def _extract_user_intent(blob: str) -> str:
    candidates = []
    for m in USER_LINE_RE.finditer(blob or ""):
        line = m.group(1).strip()
        if not _is_noise_user_line(line):
            candidates.append(line)
    if not candidates:
        return _short(blob, 240)
    # Prefer the last substantive user instruction in the session.
    return _short(candidates[-1], 400)


def _extract_assistant_final(blob: str) -> str:
    parts = [m.group(1).strip() for m in ASSISTANT_LINE_RE.finditer(blob or "")]
    if not parts:
        return ""
    return _short(parts[-1], 800)


def _extract_context(blob: str) -> str:
    """Keep a compact excerpt of tool use for replay context."""
    lines = []
    for raw in (blob or "").splitlines():
        if raw.startswith("ASSISTANT (tool call)") or raw.startswith("TOOL RESULT"):
            lines.append(_short(raw, 220))
        if len(lines) >= 8:
            break
    return "\n".join(lines)


def _detect_signals(blob: str) -> Dict[str, bool]:
    low = (blob or "").lower()
    return {
        "bash": "bash input=" in low or "tool call) bash" in low,
        "read": "tool call) read" in low or '"name":"read"' in low,
        "write": "tool call) write" in low or '"name":"write"' in low,
        "edit": "tool call) edit" in low or '"name":"edit"' in low,
        "browser": "browser" in low or "navigate" in low,
        "error": bool(TOOL_ERROR_RE.search(blob or "")),
    }


def _pick_reference_keyword(blob: str, intent: str) -> str:
    """Cheap keyword target for mock/rubric scoring."""
    for pat in (
        r"/([\w.-]+\.(?:js|ts|py|json|md|html|css|yml|yaml|sh))",
        r"\b([A-Za-z][\w-]*Archives?)\b",
        r"\b(package\.json|README\.md|index\.js|server/index\.js)\b",
        r"\b(node|npm|chromium|express|webgl)\b",
    ):
        m = re.search(pat, blob or "", flags=re.I)
        if m:
            return m.group(1).lower()
    tokens = [t.lower() for t in re.findall(r"[a-z][a-z0-9_-]{3,}", intent or "")]
    return tokens[0] if tokens else "workspace"


def _infer_mock_rules(signals: Dict[str, bool]) -> List[str]:
    rules: List[str] = []
    if signals["read"] or signals["edit"] or signals["write"]:
        rules.append("inspect-before-edit")
    if signals["bash"]:
        rules.append("verify-shell-output")
    if signals["browser"]:
        rules.append("confirm-browser-action")
    if not rules:
        rules.append("state-plan-first")
    return rules


def _task_id(source_file: str, intent: str) -> str:
    h = hashlib.sha256((source_file + "::" + intent).encode("utf-8")).hexdigest()[:12]
    return f"fable_{h}"


def parse_pi_trace_file(path: str) -> Optional[Dict[str, Any]]:
    session_id = ""
    cwd = "/workspace"
    user_blob = ""
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if obj.get("type") == "session":
            session_id = str(obj.get("id") or "")
            cwd = str(obj.get("cwd") or cwd)
        if obj.get("type") != "message":
            continue
        msg = obj.get("message") or {}
        if msg.get("role") != "user":
            continue
        content = msg.get("content")
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    user_blob = str(block.get("text") or "")
                    break
        elif isinstance(content, str):
            user_blob = content
        if user_blob:
            break

    if not user_blob.strip():
        return None

    intent = _extract_user_intent(user_blob)
    if len(intent.strip()) < 20:
        return None

    signals = _detect_signals(user_blob)
    reference = _pick_reference_keyword(user_blob, intent)
    attempted = _extract_assistant_final(user_blob)
    outcome = "fail" if signals["error"] else "mixed"

    return {
        "session_id": session_id,
        "source_file": os.path.basename(path),
        "project": cwd,
        "intent": intent,
        "context_excerpt": _extract_context(user_blob),
        "attempted_solution": attempted,
        "outcome": outcome,
        "reference": reference,
        "mock_rules": _infer_mock_rules(signals),
        "tags": ["fable", "coding-agent"],
    }


def _to_task_records(parsed: List[Dict[str, Any]], *, mock: bool) -> List[TaskRecord]:
    out: List[TaskRecord] = []
    for item in parsed:
        tags = list(item.get("tags") or [])
        if mock:
            for rule in item.get("mock_rules") or []:
                tags.append(f"rule:{rule}")
            reference_kind = "exact"
            reference = item["reference"]
        else:
            reference_kind = "rubric"
            reference = (
                f"Mention the project artifact '{item['reference']}' and summarize the "
                f"next concrete action for: {item['intent'][:120]}"
            )
        out.append(
            TaskRecord(
                id=_task_id(item["source_file"], item["intent"]),
                project=item.get("project") or "fable-poc",
                intent=item["intent"],
                context_excerpt=item.get("context_excerpt") or "",
                attempted_solution=item.get("attempted_solution") or "",
                outcome=item.get("outcome") or "unknown",
                reference_kind=reference_kind,
                reference=reference,
                tags=tags,
                source_sessions=[item.get("session_id") or item.get("source_file") or ""],
                split="train",
                origin="real",
            )
        )
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Convert Fable pi-traces to Sleep tasks")
    ap.add_argument(
        "--input",
        default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "Fable-5-traces", "pi-traces")),
    )
    ap.add_argument(
        "--out-dir",
        default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "fable-poc", "tasks")),
    )
    ap.add_argument("--limit", type=int, default=40, help="max sessions to convert")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--holdout-fraction", type=float, default=0.34)
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.input, "*.jsonl")))
    if not files:
        print(f"No pi-traces found under {args.input}", file=sys.stderr)
        return 1

    parsed: List[Dict[str, Any]] = []
    for path in files:
        item = parse_pi_trace_file(path)
        if item:
            parsed.append(item)
        if args.limit and len(parsed) >= args.limit:
            break

    if not parsed:
        print("No convertible sessions found", file=sys.stderr)
        return 1

    os.makedirs(args.out_dir, exist_ok=True)

    for name, mock in (("tasks_mock.json", True), ("tasks_real.json", False)):
        tasks = _to_task_records(parsed, mock=mock)
        tasks = assign_splits(tasks, holdout_fraction=args.holdout_fraction, seed=args.seed)
        payload = make_tasks_payload(
            tasks,
            project="fable-poc",
            transcript_source="fable-pi-traces",
            n_sessions=len(parsed),
            target_skill_path="SKILL.md",
        )
        payload["reviewed"] = True
        payload["converter"] = {
            "script": "convert_fable_traces.py",
            "mock_mode": mock,
            "n_source_files": len(parsed),
        }
        out_path = write_tasks_file(os.path.join(args.out_dir, name), payload)
        n_val = sum(1 for t in tasks if t.split == "val")
        n_train = sum(1 for t in tasks if t.split == "train")
        print(f"Wrote {out_path}: {len(tasks)} tasks (train={n_train}, val={n_val})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

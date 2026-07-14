"""Offline val baseline from exported episode verifier scores."""
from __future__ import annotations

import json
import os
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from skillopt_sleep.replay import aggregate_scores
from skillopt_sleep.types import ReplayResult, TaskRecord


def resolve_scored_episodes_path(data_dir: str) -> str:
    """Return path to episodes with ``verifier_score.total``.

    Prefer ``episodes/episodes_scored.jsonl``. Do **not** use
    ``episodes_task_coverage.jsonl`` (coverage rows have no scores).
    """
    data_dir = os.path.abspath(data_dir)
    for rel in ("episodes/episodes_scored.jsonl", "episodes_scored.jsonl"):
        path = os.path.join(data_dir, rel)
        if os.path.exists(path):
            return path
    return os.path.join(data_dir, "episodes", "episodes_scored.jsonl")


def _val_task_ids(tasks: List[TaskRecord]) -> List[str]:
    ids: List[str] = []
    for t in tasks:
        split = (t.split or "train").strip().lower()
        if split in {"val", "holdout"}:
            ids.append(str(t.id))
    return ids


def build_export_baseline_for_tasks(
    data_dir: str,
    tasks: List[TaskRecord],
    *,
    split: str = "val",
) -> Tuple[Dict[str, float], str, List[str]]:
    """Load verifier scores for this skill's val tasks only.

    Returns ``(scores, episodes_path, missing_task_ids)``. Consolidate looks up
    ``scores[task.id]`` for each val task; missing ids default to 0.0 in gate.
    """
    ep_path = resolve_scored_episodes_path(data_dir)
    all_scores = load_episode_scores(ep_path, split=split)
    want = _val_task_ids(tasks)
    scores = {tid: all_scores[tid] for tid in want if tid in all_scores}
    missing = [tid for tid in want if tid not in all_scores]
    return scores, ep_path, missing


def load_episode_scores(
    episodes_path: str,
    *,
    split: Optional[str] = "val",
) -> Dict[str, float]:
    """Map task_template_id → mean verifier ``total`` (0..1).

    When ``split`` is set (default ``val``), only episodes with that split are
    averaged. Multiple rows per template (repeated runs) are mean-aggregated.
    """
    buckets: Dict[str, List[float]] = defaultdict(list)
    if not os.path.exists(episodes_path):
        return {}
    with open(episodes_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            ep = json.loads(line)
            if split is not None and (ep.get("split") or "") != split:
                continue
            tid = ep.get("task_template_id")
            vs = ep.get("verifier_score") or {}
            total = vs.get("total")
            if tid and total is not None:
                buckets[str(tid)].append(float(total))
    return {tid: sum(vals) / len(vals) for tid, vals in buckets.items()}


def export_baseline_pairs(
    val_tasks: List[TaskRecord],
    scores: Dict[str, float],
) -> Tuple[List[Tuple[TaskRecord, ReplayResult]], float, float]:
    pairs: List[Tuple[TaskRecord, ReplayResult]] = []
    for t in val_tasks:
        soft = float(scores.get(t.id, 0.0))
        hard = 1.0 if soft >= 0.8 else 0.0
        pairs.append(
            (
                t,
                ReplayResult(
                    id=t.id,
                    hard=hard,
                    soft=soft,
                    response=t.attempted_solution or "",
                    fail_reason="" if hard >= 1.0 else "export-verifier-baseline",
                    judge_rationale="export verifier score",
                ),
            )
        )
    h, s = aggregate_scores(pairs)
    return pairs, h, s

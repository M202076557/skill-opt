"""Tests for offline export baseline score loading."""
from __future__ import annotations

import os
import sys
import unittest

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPO = os.path.abspath(os.path.join(SCRIPTS, ".."))
SKILLOPT = os.path.join(REPO, "SkillOpt")
for p in (SCRIPTS, SKILLOPT):
    if p not in sys.path:
        sys.path.insert(0, p)

from kinsight_export_baseline import (  # noqa: E402
    build_export_baseline_for_tasks,
    export_baseline_pairs,
    load_episode_scores,
    resolve_scored_episodes_path,
)
from skillopt_sleep.gate import select_gate_score  # noqa: E402
from skillopt_sleep.replay import aggregate_scores  # noqa: E402
from skillopt_sleep.types import TaskRecord  # noqa: E402


class ExportBaselineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.data_dir = os.path.join(REPO, "experiment_data")

    def test_resolve_scored_episodes_path(self) -> None:
        path = resolve_scored_episodes_path(self.data_dir)
        self.assertTrue(os.path.exists(path), path)
        self.assertIn("episodes_scored", path)
        self.assertNotIn("task_coverage", path)

    def test_load_episode_scores_val_non_empty(self) -> None:
        path = resolve_scored_episodes_path(self.data_dir)
        scores = load_episode_scores(path, split="val")
        self.assertGreater(len(scores), 0)
        self.assertIn("T03", scores)
        self.assertGreater(scores["T03"], 0.0)

    def test_task_coverage_has_no_scores(self) -> None:
        coverage = os.path.join(self.data_dir, "episodes", "episodes_task_coverage.jsonl")
        if not os.path.exists(coverage):
            self.skipTest("no task_coverage file")
        scores = load_episode_scores(coverage, split="val")
        self.assertEqual(scores, {})

    def test_build_export_baseline_for_trace_summarize(self) -> None:
        tasks = [
            TaskRecord(id="T03", project="p", intent="a", split="val"),
            TaskRecord(id="T04", project="p", intent="b", split="val"),
            TaskRecord(id="T05", project="p", intent="c", split="train"),
        ]
        scores, path, missing = build_export_baseline_for_tasks(self.data_dir, tasks)
        self.assertIn("episodes_scored", path)
        self.assertEqual(missing, [])
        self.assertEqual(set(scores.keys()), {"T03", "T04"})
        self.assertGreater(scores["T03"], 0.0)

        val_tasks = [t for t in tasks if t.split == "val"]
        pairs, hard, soft = export_baseline_pairs(val_tasks, scores)
        self.assertEqual(len(pairs), 2)
        mixed = select_gate_score(hard, soft, "mixed", 0.5)
        self.assertGreater(mixed, 0.0)


if __name__ == "__main__":
    unittest.main()

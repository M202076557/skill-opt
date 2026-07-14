"""Kinsight replay + Kingsoft judge, with thinking-aware reflect."""
from __future__ import annotations

from typing import List, Tuple

from kinsight_reflect import reflect_kinsight
from kinsight_replay_backend import KinsightReplayBackend
from skillopt_sleep.types import EditRecord, ReplayResult, TaskRecord


class KinsightThinkingBackend(KinsightReplayBackend):
    """Replay via Kinsight; reflect uses full thinking trajectories."""

    name = "kinsight-thinking"

    def reflect(
        self,
        failures: List[Tuple[TaskRecord, ReplayResult]],
        successes,
        skill: str,
        memory: str,
        *,
        edit_budget: int,
        evolve_skill: bool,
        evolve_memory: bool,
    ) -> List[EditRecord]:
        return reflect_kinsight(
            self,
            failures,
            successes,
            skill,
            memory,
            edit_budget=edit_budget,
            evolve_skill=evolve_skill,
            evolve_memory=evolve_memory,
            include_thinking=True,
        )

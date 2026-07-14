"""Kinsight agent replay + Kingsoft LLM judge/reflect for SkillOpt-Sleep."""
from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List, Optional

import httpx

from kscc_openai_backend import KingsoftOpenAIBackend
from skillopt_sleep.types import TaskRecord


def _tag_value(task: TaskRecord, prefix: str) -> str:
    p = prefix + ":"
    for tag in task.tags:
        if tag.startswith(p):
            return tag[len(p) :]
    return ""


def build_skillopt_message(
    task: TaskRecord,
    *,
    skill_text: str = "",
    inject_skill: bool = True,
) -> str:
    task_id = task.id
    split = task.split or "train"
    failure_mode = _tag_value(task, "failure_mode") or None
    meta = {
        "task_template_id": task_id,
        "split": split,
        "failure_mode": failure_mode,
        "skillopt": True,
    }
    header = f"[SKILLOPT task={task_id} split={split}]"
    if failure_mode:
        header += f" [failure_mode={failure_mode}]"
    parts: List[str] = []
    if inject_skill and skill_text.strip():
        parts.append("[SKILL_DOC_OVERRIDE — follow for this run only]")
        parts.append(skill_text.strip())
        parts.append("[/SKILL_DOC_OVERRIDE]")
        parts.append("")
    parts.extend([header, task.intent.strip(), f'metadata={json.dumps(meta, ensure_ascii=False)}'])
    return "\n".join(parts)


class KinsightReplayBackend(KingsoftOpenAIBackend):
    """Replay tasks via Kinsight Agent API; score/reflect via Kingsoft OpenAPI."""

    name = "kinsight-replay"

    def __init__(
        self,
        *,
        kinsight_cfg: Dict[str, Any],
        kingsoft_cfg: Optional[Dict[str, Any]] = None,
    ) -> None:
        ks = kingsoft_cfg or {}
        super().__init__(
            base_url=str(ks.get("base_url") or ""),
            api_key=str(ks.get("api_key") or ""),
            model=str(ks.get("model") or ""),
            timeout=int(ks.get("timeout", 180) or 180),
        )
        self.kinsight_base_url = str(kinsight_cfg.get("base_url") or "").rstrip("/")
        prefix = str(kinsight_cfg.get("api_prefix") or "/api/v1/kinsight-server")
        if not prefix.startswith("/"):
            prefix = "/" + prefix
        self.kinsight_api_prefix = prefix.rstrip("/")
        self.kinsight_user_id = str(kinsight_cfg.get("user_id") or "")
        self.kinsight_auth_token = str(kinsight_cfg.get("auth_token") or "")
        self.verify_ssl = bool(kinsight_cfg.get("verify_ssl", False))
        self.inject_skill = bool(kinsight_cfg.get("inject_skill_in_message", True))
        self.request_timeout = int(kinsight_cfg.get("request_timeout_seconds", 300) or 300)
        self._http: Optional[httpx.Client] = None
        self.last_replay_error = ""

    def _http_client(self) -> httpx.Client:
        if self._http is None:
            self._http = httpx.Client(verify=self.verify_ssl, timeout=self.request_timeout)
        return self._http

    def _agent_id(self, task: TaskRecord) -> str:
        agent_id = _tag_value(task, "agent_release")
        if not agent_id:
            raise ValueError(f"task {task.id} missing agent_release tag")
        return agent_id

    def _run_agent(self, agent_id: str, message: str) -> str:
        if not (self.kinsight_base_url and self.kinsight_user_id and self.kinsight_auth_token):
            self.last_replay_error = "missing kinsight base_url/user_id/auth_token"
            return ""
        url = f"{self.kinsight_base_url}{self.kinsight_api_prefix}/agents/{agent_id}/runs"
        headers = {
            "Authorization": f"Bearer {self.kinsight_auth_token}",
            "X-User-ID": self.kinsight_user_id,
        }
        data = {
            "message": message,
            "stream": "false",
            "user_id": self.kinsight_user_id,
        }
        last_exc: Any = None
        for attempt in range(3):
            try:
                resp = self._http_client().post(url, headers=headers, data=data)
                if resp.status_code != 200:
                    last_exc = f"http {resp.status_code}: {resp.text[:240]}"
                    time.sleep(1.5 * (attempt + 1))
                    continue
                body = resp.json()
                if body.get("code") != 0:
                    last_exc = f"code={body.get('code')} msg={body.get('message')}"
                    time.sleep(1.5 * (attempt + 1))
                    continue
                text = str((body.get("data") or {}).get("response") or "").strip()
                if text:
                    return text
                last_exc = "empty response"
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
            time.sleep(1.5 * (attempt + 1))
        self.last_replay_error = str(last_exc or "kinsight-replay-failed")
        return ""

    def attempt(self, task: TaskRecord, skill: str, memory: str, sample_id: int = 0) -> str:
        message = build_skillopt_message(task, skill_text=skill, inject_skill=self.inject_skill)
        return self._run_agent(self._agent_id(task), message)

    def reflect(
        self,
        failures,
        successes,
        skill: str,
        memory: str,
        *,
        edit_budget: int,
        evolve_skill: bool,
        evolve_memory: bool,
    ):
        from kinsight_reflect import reflect_kinsight
        from skillopt_sleep.types import EditRecord

        return reflect_kinsight(
            self,
            failures,
            successes,
            skill,
            memory,
            edit_budget=edit_budget,
            evolve_skill=evolve_skill,
            evolve_memory=evolve_memory,
            include_thinking=False,
        )

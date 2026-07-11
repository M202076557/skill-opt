"""Kingsoft / OpenAI-compatible backend for SkillOpt-Sleep PoC."""
from __future__ import annotations

import random
import time
from typing import Any, Optional

from skillopt_sleep.backend import CliBackend

from llm_config import load_llm_config


class KingsoftOpenAIBackend(CliBackend):
    name = "kingsoft-openai"

    def __init__(
        self,
        *,
        base_url: str = "",
        api_key: str = "",
        model: str = "",
        timeout: int = 180,
    ) -> None:
        cfg = load_llm_config() if not (base_url and api_key and model) else {
            "base_url": base_url,
            "api_key": api_key,
            "model": model,
        }
        self.base_url = str(cfg.get("base_url") or "").rstrip("/")
        self.api_key = str(cfg.get("api_key") or "")
        self.config_source = str(cfg.get("source") or "")
        self.deployment = model or str(cfg.get("model") or "deepseek-v3.1")
        super().__init__(model=self.deployment, timeout=timeout)
        self.name = f"kingsoft-openai:{self.deployment}"
        self._client = None
        self.last_http_error = ""

    def _get_client(self):
        if self._client is None:
            try:
                from openai import OpenAI
            except ImportError as exc:  # pragma: no cover
                raise RuntimeError("pip install openai") from exc
            self._client = OpenAI(
                base_url=self.base_url,
                api_key=self.api_key,
                max_retries=2,
                timeout=self.timeout,
            )
        return self._client

    def _call(self, prompt: str, *, max_tokens: int = 1024, retries: int = 4) -> str:
        if not self.base_url or not self.api_key:
            self.last_call_error = "missing base_url or api_key"
            return ""
        client = self._get_client()
        last_exc: Any = None
        for attempt in range(max(1, retries)):
            try:
                resp = client.chat.completions.create(
                    model=self.deployment,
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=max_tokens,
                    temperature=0.2,
                )
                text = (resp.choices[0].message.content or "").strip()
                try:
                    usage = resp.usage
                    self._tokens += (getattr(usage, "prompt_tokens", 0) or 0) + (
                        getattr(usage, "completion_tokens", 0) or 0
                    )
                except Exception:
                    pass
                if text:
                    return text
                last_exc = "empty-response"
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                self.last_http_error = str(exc)
            if attempt < retries - 1:
                time.sleep(min(8.0, (2 ** attempt) * 0.5) + random.random() * 0.4)
        self.last_call_error = str(last_exc or "kingsoft-call-failed")
        return ""


# backward compat alias
KsccOpenAIBackend = KingsoftOpenAIBackend

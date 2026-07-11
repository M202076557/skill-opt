#!/usr/bin/env python3
"""Smoke-test Kingsoft OpenAPI (mcp-ai-server compatible)."""
from __future__ import annotations

import argparse
import json
import os
import sys

SKILLOPT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "SkillOpt"))
SCRIPTS_ROOT = os.path.dirname(__file__)
for p in (SKILLOPT_ROOT, SCRIPTS_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

from kscc_openai_backend import KingsoftOpenAIBackend
from llm_config import load_llm_config


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", default="Reply with exactly: OK")
    ap.add_argument("--model", default="")
    args = ap.parse_args()

    cfg = load_llm_config()
    model = args.model or cfg.get("model", "deepseek-v3.1")
    print("Resolved LLM config:")
    print(json.dumps({**cfg, "api_key": f"<redacted len={len(cfg.get('api_key',''))}>", "model": model}, indent=2, ensure_ascii=False))

    backend = KingsoftOpenAIBackend(
        base_url=cfg.get("base_url", ""),
        api_key=cfg.get("api_key", ""),
        model=model,
    )
    out = backend._call(args.prompt, max_tokens=32)
    if not out:
        print("FAILED:", backend.last_call_error or backend.last_http_error, file=sys.stderr)
        print(
            "\nIf error is ClientForbidden/ApiKeyForbidden, the gateway rejected this client/key.",
            "Contact admin to enable the API key on mgw.proxy.ksyun.com.",
            file=sys.stderr,
        )
        return 2
    print("SUCCESS:", out[:500])
    print("tokens_used:", backend.tokens_used())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

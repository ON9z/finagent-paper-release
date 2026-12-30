# -*- coding: utf-8 -*-
"""Optional LLM candidate generator for thesis arms.

The key is read only from the server environment (``DEEPSEEK_API_KEY``); it is
never logged or returned.  With no key, the caller must use the quant arm or a
fake function in tests.
"""
from __future__ import annotations

import os
from typing import Callable

SCHEMA = {
    "type": "object",
    "properties": {
        "symbol": {"type": "string"},
        "direction": {"type": "string", "enum": ["BUY", "SELL"]},
        "price": {"type": "number"},
        "quantity": {"type": "integer"},
        "hypothesis": {"type": "string"},
    },
    "required": ["symbol", "direction", "price", "quantity", "hypothesis"],
}

EXTRACT_SCHEMA = {
    "type": "object",
    "properties": {
        "symbol": {"type": "string"},
        "pre_close": {"type": "number"},
        "volume": {"type": "number"},
        "notes": {"type": "string"},
    },
    "required": ["symbol"],
}

SYSTEM = (
    "You are a candidate order generator for A-share paper research. "
    "Return one order in the requested JSON shape. You cannot execute. "
    "Respect T+1, board-lot rules (688xxx min 200, then +1), price limits, ST and session rules. "
    "If the context is invalid, still return a concrete candidate; the "
    "validator will reject it and the feedback loop will correct it."
)

EXTRACT_SYSTEM = (
    "You extract point-in-time facts for an A-share research task. "
    "Use only the values given in the prompt; do not add later information. "
    "Return JSON facts, not an order."
)


def make_llm_fn(*, model: str = "deepseek-flash",
                temperature: float = 0.0) -> Callable[[str, dict], dict]:
    from src.agent.llm_client import LLMClient

    client = LLMClient(provider="deepseek", model=model,
                       temperature=temperature, task="thesis")

    def _fn(prompt: str, facts: dict) -> dict:
        if facts.get("stage") == "extract":
            try:
                env = client.chat_structured(
                    prompt, EXTRACT_SCHEMA, schema_name="thesis_facts",
                    system=EXTRACT_SYSTEM, temperature=temperature, retry=0)
                data = env.get("parsed") if isinstance(env, dict) else None
                if not isinstance(data, dict) and isinstance(env, dict):
                    data = env.get("data")
                usage = getattr(client, "last_usage", None) or {}
                tokens = int(usage.get("total_tokens") or 0) if isinstance(usage, dict) else 0
                return {"facts": data if isinstance(data, dict) else {},
                        "calls": 1, "tokens": tokens}
            except Exception as exc:  # noqa: BLE001
                return {"facts": {}, "calls": 1, "tokens": 0,
                        "error": type(exc).__name__}
        try:
            env = client.chat_structured(
                prompt, SCHEMA, schema_name="thesis_candidate",
                system=SYSTEM, temperature=temperature, retry=0)
            data = env.get("parsed") if isinstance(env, dict) else None
            if not isinstance(data, dict) and isinstance(env, dict):
                data = env.get("data")
            if not isinstance(data, dict):
                data = {}
            candidate = {
                "symbol": str(data.get("symbol") or facts.get("symbol") or ""),
                "direction": str(data.get("direction") or data.get("side")
                                  or "BUY").upper(),
                "price": float(data.get("price") or facts.get("pre_close") or 0),
                "quantity": int(data.get("quantity") or 100),
            }
            usage = getattr(client, "last_usage", None) or {}
            tokens = int(usage.get("total_tokens") or 0) if isinstance(usage, dict) else 0
            return {"candidate": candidate, "calls": 1, "tokens": tokens,
                    "raw_ok": bool(env.get("ok")) if isinstance(env, dict) else False}
        except Exception as exc:  # noqa: BLE001
            return {"candidate": {"symbol": str(facts.get("symbol") or ""),
                                  "direction": "BUY",
                                  "price": float(facts.get("pre_close") or 0),
                                  "quantity": 100},
                    "calls": 1, "tokens": 0,
                    "error": type(exc).__name__}
    return _fn

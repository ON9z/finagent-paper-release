# -*- coding: utf-8 -*-
"""Regression: read the structured result from ``parsed``, not ``data``."""
from __future__ import annotations

import pytest

from src.agent import llm_client
from src.thesis import llm


class _FakeClient:
    last_usage = {"total_tokens": 7}

    def __init__(self, *args, **kwargs):
        pass

    def chat_structured(self, prompt, schema, **kwargs):
        if schema is llm.EXTRACT_SCHEMA:
            return {"parsed": {"symbol": "600000", "pre_close": 10.0},
                    "ok": True}
        # The model in production emitted ``side``, not ``direction``.
        return {"parsed": {"symbol": "600000", "side": "buy", "price": 9.9,
                           "quantity": 200}, "ok": False}


def test_candidate_reads_parsed_and_accepts_side(monkeypatch):
    monkeypatch.setattr(llm_client, "LLMClient", _FakeClient)
    fn = llm.make_llm_fn()
    got = fn("prompt", {"symbol": "600000", "pre_close": 10.0})
    assert got["candidate"] == {"symbol": "600000", "direction": "BUY",
                                "price": 9.9, "quantity": 200}
    assert got["tokens"] == 7


def test_extraction_reads_parsed(monkeypatch):
    monkeypatch.setattr(llm_client, "LLMClient", _FakeClient)
    fn = llm.make_llm_fn()
    got = fn("prompt", {"stage": "extract"})
    assert got["facts"] == {"symbol": "600000", "pre_close": 10.0}

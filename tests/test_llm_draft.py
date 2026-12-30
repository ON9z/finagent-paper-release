# -*- coding: utf-8 -*-
"""LLM draft: fake OpenAI-compatible provider; key never leaves the server."""
from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from src.research import llm_draft

KEY = "sk-test-secret-xyz"
FACTORS = [
    {"name": "size", "direction": "low", "state": "observing",
     "description": "小市值"},
    {"name": "idio_vol", "direction": "high", "state": "untested",
     "description": "异质波动"},
]


class _Provider:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0
        self.auth = []
        provider = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                self.rfile.read(length)
                provider.calls += 1
                provider.auth.append(self.headers.get("Authorization"))
                reply = provider.replies[min(provider.calls - 1,
                                             len(provider.replies) - 1)]
                if isinstance(reply, int):
                    self.send_response(reply)
                    self.end_headers()
                    self.wfile.write(b"{}")
                    return
                if reply == "slow":
                    time.sleep(0.6)
                    reply = {"terms": []}
                body = json.dumps({"choices": [{"message": {
                    "content": json.dumps(reply) if not isinstance(reply, str)
                    else reply}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}/v1"

    def close(self):
        self.server.shutdown()


@pytest.fixture
def provider(monkeypatch):
    def start(replies):
        p = _Provider(replies)
        monkeypatch.setenv("FINAGENT_LLM_API_KEY", KEY)
        monkeypatch.setenv("FINAGENT_LLM_BASE", p.base)
        monkeypatch.setenv("FINAGENT_LLM_MODEL", "fake-model")
        return p
    return start


def test_success_and_key_not_leaked(provider, capsys):
    p = provider([{"terms": [{"name": "size", "weight": -1}],
                   "top_k": 20, "rebalance_days": 5, "weighting": "score",
                   "note": "小市值"}])
    try:
        out = llm_draft.draft_from_text("小市值策略", factors=FACTORS)
    finally:
        p.close()
    assert out["ok"] is True
    assert out["terms"] == [{"name": "size", "weight": -1.0}]
    assert out["model"] == "fake-model"
    assert p.auth and p.auth[0] == "Bearer " + KEY
    assert KEY not in json.dumps(out)
    assert KEY not in capsys.readouterr().err


def test_one_repair_round(provider):
    p = provider([
        {"terms": [{"name": "made_up", "weight": 1}]},
        {"terms": [{"name": "size", "weight": -1}], "top_k": 10,
         "rebalance_days": 5, "weighting": "score"},
    ])
    try:
        out = llm_draft.draft_from_text("小市值", factors=FACTORS)
    finally:
        p.close()
    assert out["ok"] is True and p.calls == 2


def test_invalid_after_repair(provider):
    p = provider([{"terms": [{"name": "made_up", "weight": 1}]}])
    try:
        out = llm_draft.draft_from_text("小市值", factors=FACTORS)
    finally:
        p.close()
    assert out["ok"] is False and out["error"] == "llm_invalid_terms"
    assert any(e.startswith("unknown_factor") for e in out["errors"])


def test_http_401_maps_to_status_only(provider):
    p = provider([401])
    try:
        out = llm_draft.draft_from_text("x y", factors=FACTORS)
    finally:
        p.close()
    assert out == {"ok": False, "error": "llm_http:401"}


def test_timeout(provider):
    p = provider(["slow"])
    try:
        out = llm_draft.draft_from_text("x y", factors=FACTORS, timeout=0.1)
    finally:
        p.close()
    assert out["error"] == "llm_timeout"


def test_bad_json(provider):
    p = provider(["no json here"])
    try:
        out = llm_draft.draft_from_text("x y", factors=FACTORS)
    finally:
        p.close()
    assert out["error"] == "llm_bad_json"


def test_not_configured(monkeypatch):
    monkeypatch.delenv("FINAGENT_LLM_API_KEY", raising=False)
    assert llm_draft.configured() is False
    assert llm_draft.draft_from_text("x y", factors=FACTORS) == {
        "ok": False, "error": "llm_not_configured"}


GOOD_FACTOR = {
    "kind": "factor", "name": "low_vol_60d", "title": "60日低波动",
    "definition": "过去60日收益波动越低分数越高",
    "formula": "-1 * ts_std(close / delay(close,1) - 1, 60)",
    "params": {"window": 60}, "direction": "low",
    "risks": ["与市值相关"], "validation_plan": ["IC", "分层", "样本外"]}
GOOD_STRATEGY = {
    "kind": "strategy", "name": "trend_break", "title": "突破",
    "definition": "收盘突破20日高点买入",
    "rules": [{"when": "收盘价 > 20日最高", "action": "buy"},
              {"when": "跌破10日最低", "action": "sell"}],
    "risks": ["震荡市假信号"], "validation_plan": ["回测", "样本外"]}


def test_validate_hypothesis_accepts_whitelisted_formula():
    clean, errors = llm_draft.validate_hypothesis(GOOD_FACTOR, "factor")
    assert errors == [] and clean["inputs"] == ["close"]
    clean, errors = llm_draft.validate_hypothesis(GOOD_STRATEGY, "strategy")
    assert errors == [] and len(clean["rules"]) == 2


@pytest.mark.parametrize("formula", [
    "import os", "__class__", "df.eval('x')", "close'", "close[0]",
    "unknown_field + 1", "ts_std(close,", "a" * 201,
    "close; import os", "close.__class__",
])
def test_validate_hypothesis_rejects_bad_formula(formula):
    bad = dict(GOOD_FACTOR)
    bad["formula"] = formula
    clean, errors = llm_draft.validate_hypothesis(bad, "factor")
    assert clean is None and errors


def test_validate_hypothesis_rejects_bad_rules():
    bad = dict(GOOD_STRATEGY)
    bad["rules"] = [{"when": "x", "action": "short"}]
    clean, errors = llm_draft.validate_hypothesis(bad, "strategy")
    assert clean is None and "rule_action" in errors


def test_hypothesis_from_text_with_repair(provider):
    p = provider([{"kind": "factor", "name": "x"},
                  GOOD_FACTOR])
    try:
        out = llm_draft.hypothesis_from_text("低波动因子", kind="factor")
    finally:
        p.close()
    assert out["ok"] is True and p.calls == 2
    assert out["hypothesis"]["formula"].startswith("-1")
    assert KEY not in json.dumps(out)


def test_hypothesis_from_text_bad_after_repair(provider):
    p = provider([{"kind": "factor", "name": "x"}])
    try:
        out = llm_draft.hypothesis_from_text("低波动因子", kind="factor")
    finally:
        p.close()
    assert out["error"] == "llm_invalid_hypothesis" and out["errors"]


def test_prompt_for_is_public_material():
    prompt = llm_draft.prompt_for("factor")
    assert "formula" in prompt["system"]
    terms = llm_draft.prompt_for("terms", FACTORS)
    assert "size" in terms["system"] and KEY not in terms["system"]

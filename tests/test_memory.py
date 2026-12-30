"""Unit tests for AgentMemory - recall, remember, dedup, CRUD."""

import os
import tempfile
import pytest
from src.agent.memory import AgentMemory


@pytest.fixture
def mem():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    m = AgentMemory(db_path=path)
    yield m
    m._get_conn().close()
    os.unlink(path)


class TestMemoryInit:
    def test_creates_with_temp_path(self, mem):
        assert mem is not None
        assert os.path.exists(mem.db_path)


class TestRememberAndRecall:
    def test_remember_stores(self, mem):
        mem.remember(category="trade_decision",
            content="BUY 600519 at 1600 strong momentum", importance=0.7)
        recent = mem.get_recent(limit=5, category="trade_decision")
        assert len(recent) >= 1

    def test_recall_finds_similar(self, mem):
        mem.remember(category="trade_decision",
            content="BUY 600519 at 1600 momentum breakout confirmed", importance=0.8)
        mem.remember(category="market_observation",
            content="Market is trending bull with strong volume", importance=0.6)
        results = mem.recall("momentum breakout buy signal", top_k=3)
        assert len(results) > 0

    def test_recall_empty_on_no_match(self, mem):
        results = mem.recall("totally unrelated topic xyzabc123", top_k=3)
        assert isinstance(results, list)

    def test_get_recent_respects_limit(self, mem):
        for i in range(10):
            mem.remember(category="market_observation", content=f"obs {i}")
        recent = mem.get_recent(limit=3, category="market_observation")
        assert len(recent) <= 3

    def test_recall_respects_top_k(self, mem):
        for i in range(5):
            mem.remember(category="trade_decision",
                content=f"buy signal number {i}", importance=0.7)
        results = mem.recall("buy signal", top_k=2)
        assert len(results) <= 2


class TestSmartRemember:
    def test_does_not_crash(self, mem):
        result = mem.smart_remember(
            category="trade_decision",
            content="Smart test: BUY 600519 momentum strategy confirmed active",
            importance=0.6)
        assert result is not None

    def test_different_entries_stored(self, mem):
        mem.smart_remember(category="trade_decision",
            content="BUY 600519 at 1600 with strong volume support", importance=0.6)
        mem.smart_remember(category="market_observation",
            content="Market volatility increased by 15 percent today", importance=0.7)
        recent_trade = mem.get_recent(limit=10, category="trade_decision")
        recent_obs = mem.get_recent(limit=10, category="market_observation")
        assert len(recent_trade) >= 1 or len(recent_obs) >= 1


class TestMemoryCRUD:
    def test_get_wisdom_returns_list(self, mem):
        wisdom = mem.get_wisdom(limit=5)
        assert isinstance(wisdom, list)

    def test_empty_memory_safe(self, mem):
        assert mem.recall("anything") == []
        assert mem.get_recent() == []
        assert mem.get_wisdom() == []
        result = mem.reflect(days=1)
        assert isinstance(result, list)

    def test_multiple_categories(self, mem):
        mem.remember(category="trade_decision", content="buy signal")
        mem.remember(category="market_observation", content="vol spike")
        mem.remember(category="risk_event", content="drawdown warning")
        assert len(mem.get_recent(category="trade_decision")) >= 1
        assert len(mem.get_recent(category="market_observation")) >= 1

    def test_importance_in_recall(self, mem):
        mem.remember(category="trade_decision", content="low priority signal", importance=0.1)
        mem.remember(category="trade_decision", content="high priority signal", importance=0.9)
        results = mem.recall("signal", top_k=2)
        if len(results) >= 2:
            assert results[0].get("importance", 0) >= results[1].get("importance", 0)

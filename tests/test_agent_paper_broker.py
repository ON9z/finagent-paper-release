from __future__ import annotations

import pytest

from src.agent.agent_paper_broker import AgentPaperBroker


class FakePortfolio:
    def __init__(self, name):
        self._pf_name = name
        self._use_sqlite3 = True


class RecordingBroker:
    def __init__(self):
        self.calls = []

    def place_order(self, **kwargs):
        self.calls.append(kwargs)
        return {"success": True, "order_id": 1, "status": "FILLED", "reason": ""}


def test_agent_paper_forwards():
    rec = RecordingBroker()
    b = AgentPaperBroker(FakePortfolio("agent_paper"), broker_factory=lambda p: rec)
    raw = b.place_order(symbol="000001", direction="BUY", quantity=100)
    assert raw["success"] is True
    assert len(rec.calls) == 1


def test_other_account_is_refused():
    rec = RecordingBroker()
    b = AgentPaperBroker(FakePortfolio("main_paper"), broker_factory=lambda p: rec)
    with pytest.raises(PermissionError):
        b.place_order(symbol="000001", direction="BUY", quantity=100)
    assert rec.calls == []

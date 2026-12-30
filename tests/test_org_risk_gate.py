# -*- coding: utf-8 -*-
"""Org risk gate: projected breach denies under enforce; clean passes."""
from __future__ import annotations

from src.agent import org_handlers


def _handler(monkeypatch, *, enforce=True):
    monkeypatch.setattr(org_handlers.sizer, "resolve_price",
                        lambda *a, **k: 10.0)
    monkeypatch.setattr(org_handlers.sizer, "size_order_with_reason",
                        lambda *a, **k: (1000, ""))
    monkeypatch.setattr(org_handlers, "_industry_map",
                        lambda conn: {"A": "bank", "B": "tech"})
    h = object.__new__(org_handlers.Wave1Handlers)
    h.market_conn = None
    h.account = "agent_paper"
    h.risk_returns = [0.0] * 30
    h.risk_config = {"mode": "shadow",
                     "enforce_accounts": ["agent_paper"] if enforce else [],
                     "limits": {"max_single": 0.10, "max_industry": 0.30,
                                "max_gross": 0.95, "max_top5": 0.60,
                                "max_hhi": 0.25, "max_var95": 0.03,
                                "min_var_history": 20}}
    return h


def _metrics(weight=0.0):
    return {"nav": 100_000.0, "cash": 80_000.0,
            "positions": [{"symbol": "A", "qty": int(weight * 10_000),
                           "price": 10.0,
                           "market_value": weight * 100_000.0,
                           "weight": weight}]}


def test_projected_single_name_breach_is_denied_under_enforce(monkeypatch):
    h = _handler(monkeypatch, enforce=True)
    ok, detail, reason = h._risk_gate(
        _metrics(0.20), {"side": "BUY", "quantity": 1000, "price": 10.0},
        "A", "2026-12-07")
    assert ok is False
    assert reason == "risk_gate:max_single"
    assert "mode=enforce" in detail


def test_shadow_records_but_does_not_deny(monkeypatch):
    h = _handler(monkeypatch, enforce=False)
    ok, detail, reason = h._risk_gate(
        _metrics(0.20), {"side": "BUY", "quantity": 1000, "price": 10.0},
        "A", "2026-12-07")
    assert ok is True and reason == ""
    assert "mode=shadow" in detail


def test_clean_target_passes_under_enforce(monkeypatch):
    h = _handler(monkeypatch, enforce=True)
    ok, detail, reason = h._risk_gate(
        _metrics(0.0), {"side": "BUY", "quantity": 1000, "price": 10.0},
        "A", "2026-12-07")
    assert ok is True and reason == ""
    assert "ok=True" in detail

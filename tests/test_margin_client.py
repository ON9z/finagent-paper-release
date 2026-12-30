"""Margin aggregation: SSE range + per-day SZSE (亿元 -> 元).

The 2026-12-02 outage: ``ak.stock_margin_sse(start_date=...)`` without
``end_date`` raises a column-length ValueError inside akshare 1.19, and the
SZSE aggregate frame has no date column and reports in 亿元. These tests pin the
combined-by-date arithmetic without touching the network.
"""
from __future__ import annotations

import sys
import types

import pandas as pd

from src.data.sources.akshare_client import AKShareClient


def _fake_akshare(*, szse_days=("20261201",), szse_billion=1000.0):
    mod = types.ModuleType("akshare")

    def stock_margin_sse(start_date=None, end_date=None):
        if end_date is None:
            raise ValueError("Length mismatch: Expected axis has 0 elements")
        return pd.DataFrame({
            "信用交易日期": ["20261130", "20261201"],
            "融资余额": [1.0e12, 1.1e12],
            "融资买入额": [5.0e10, 6.0e10],
        })

    def stock_margin_szse(date=None):
        if date not in szse_days:
            raise ValueError("empty frame for unpublished day")
        return pd.DataFrame({
            "融资买入额": [szse_billion / 10],
            "融资余额": [szse_billion],
            "融券卖出量": [0.1],
            "融券余量": [0.1],
            "融券余额": [szse_billion / 100],
            "融资融券余额": [szse_billion * 1.01],
        })

    mod.stock_margin_sse = stock_margin_sse
    mod.stock_margin_szse = stock_margin_szse
    return mod


def test_margin_combines_both_exchanges_per_date(monkeypatch):
    monkeypatch.setitem(sys.modules, "akshare", _fake_akshare())
    client = AKShareClient()
    client._cache.clear() if hasattr(client, "_cache") else None
    df = client.get_margin_data("20261130", "20261201")
    by_date = {r["date"]: r for _, r in df.iterrows()}

    # SZSE 1000 亿元 = 1e11 元, added only on the day SZSE published (12-01);
    # 11-30 keeps its SSE-only figure rather than inventing a partner.
    assert by_date["20261130"]["margin_balance"] == 1.0e12
    assert by_date["20261201"]["margin_balance"] == 1.1e12 + 1e11
    assert by_date["20261201"]["margin_buy"] == 6.0e10 + (1000.0 / 10) * 1e8
    assert by_date["20261201"]["short_balance"] == (1000.0 / 100) * 1e8


def test_margin_keeps_sse_row_when_szse_day_is_unpublished(monkeypatch):
    monkeypatch.setitem(sys.modules, "akshare", _fake_akshare(szse_days=()))
    client = AKShareClient()
    client._cache.clear() if hasattr(client, "_cache") else None
    df = client.get_margin_data("20261130", "20261201")
    assert len(df) == 2
    # SSE-only: the row is still returned (freshness over silent starvation),
    # and the absence is logged rather than invented.
    assert float(df.iloc[-1]["margin_balance"]) == 1.1e12
    assert pd.isna(df.iloc[-1]["short_balance"])

# -*- coding: utf-8 -*-
"""Intraday snapshot for the screener (partial-day, price/volume only).

The public product shows a *separate* intraday list; it never overwrites the
close list and is labelled as an estimate. This module builds today's synthetic
daily row from ``minute_bars`` plus the previous close, then hands a panel to
``src.selection.screener.run_screen(panel_override=...)``.

Only price/volume factors are supported: fundamental/valuation inputs would be
stale or unavailable intraday, so those specs are rejected explicitly.
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from src.agent import factor_library as fl
from src.research.panel import load_panel

DEFAULT_MINUTE_DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
DEFAULT_MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
PRICE_VOLUME_INPUTS = {
    "open", "high", "low", "close", "pre_close", "volume", "amount",
    "change_pct",
}


def spec_supported(terms: list[dict]) -> tuple[bool, list[str]]:
    need: set[str] = set()
    for term in terms:
        name = str(term.get("factor") or "")
        meta = fl.FACTORS.get(name)
        if meta is None:
            return False, [f"unknown_factor:{name}"]
        need |= set(meta["inputs"])
    bad = sorted(need - PRICE_VOLUME_INPUTS)
    return (not bad), bad


def _last_daily_date(market_db: str, day: str) -> str | None:
    conn = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
    try:
        row = conn.execute(
            "SELECT MAX(date) FROM stock_daily_qfq WHERE date<?",
            (day,)).fetchone()
    finally:
        conn.close()
    return str(row[0])[:10] if row and row[0] else None


def _minute_agg(minute_db: str, day: str) -> pd.DataFrame:
    start = f"{day} 09:30"
    end = f"{day} 15:30"
    conn = sqlite3.connect(f"file:{minute_db}?mode=ro", uri=True)
    try:
        df = pd.read_sql_query(
            "SELECT code, timestamp, open, high, low, close, volume, amount"
            " FROM minute_bars WHERE timestamp>=? AND timestamp<=?"
            " ORDER BY code, timestamp", conn, params=(start, end))
    finally:
        conn.close()
    if df.empty:
        return df
    df["code"] = df["code"].astype(str)

    def _day_total(values: pd.Series) -> float:
        """Minute volume/amount are cumulative in the producer.

        If the series is non-decreasing, the last bar is the day total; keep a
        sum fallback for genuinely incremental feeds so a non-monotonic series
        is not undercounted.
        """
        vals = [float(v) for v in values]
        if len(vals) > 1 and all(b >= a for a, b in zip(vals, vals[1:])):
            return vals[-1]
        return sum(vals)

    rows = []
    for code, group in df.groupby("code", sort=True):
        group = group.sort_values("timestamp")
        rows.append({
            "symbol": code,
            "open": float(group.iloc[0]["open"]),
            "high": float(group["high"].max()),
            "low": float(group["low"].min()),
            "close": float(group.iloc[-1]["close"]),
            "volume": _day_total(group["volume"]),
            "amount": _day_total(group["amount"]),
        })
    return pd.DataFrame(rows)


def build_intraday_panel(day: str, terms: list[dict], *,
                         universe: str = "main",
                         market_db: str = DEFAULT_MARKET_DB,
                         minute_db: str = DEFAULT_MINUTE_DB,
                         lookback_days: int = 400
                         ) -> tuple[pd.DataFrame | None, dict]:
    ok, bad = spec_supported(terms)
    if not ok:
        return None, {"ok": False, "reason": "unsupported_intraday_spec",
                      "inputs": bad}
    last = _last_daily_date(market_db, day)
    if last is None:
        return None, {"ok": False, "reason": "no_previous_close"}
    snap = _minute_agg(minute_db, day)
    if snap.empty:
        return None, {"ok": False, "reason": "no_intraday_bars"}
    need: set[str] = {"open", "high", "low", "close", "pre_close", "volume",
                      "amount", "change_pct", "turnover", "total_mv",
                      "circ_mv", "industry", "is_st", "list_date"}
    for term in terms:
        need |= set(fl.FACTORS[term["factor"]]["inputs"])
    start = (date.fromisoformat(last) - timedelta(days=lookback_days)).isoformat()
    base = load_panel(start, last, sorted(need), universe=universe,
                      db_path=market_db, assert_end=None)
    base["symbol"] = base["symbol"].astype(str)
    prev = base[pd.to_datetime(base["date"]).dt.strftime("%Y-%m-%d")
                == last].set_index("symbol")
    today = []
    for row in snap.itertuples(index=False):
        if row.symbol not in prev.index:
            continue
        src = prev.loc[row.symbol].to_dict()
        prev_close = float(src.get("close") or 0)
        if prev_close <= 0:
            continue
        ratio = row.close / prev_close
        src.update({
            "date": pd.Timestamp(day), "symbol": row.symbol,
            "open": row.open, "high": max(row.high, row.low),
            "low": min(row.high, row.low), "close": row.close,
            "pre_close": prev_close,
            "volume": row.volume, "amount": row.amount,
            "change_pct": (ratio - 1.0) * 100.0,
        })
        if src.get("turnover") is not None:
            src["turnover"] = float(src["turnover"]) * max(ratio, 0.0)
        for key in ("total_mv", "circ_mv"):
            if src.get(key) is not None:
                src[key] = float(src[key]) * ratio
        today.append(src)
    if not today:
        return None, {"ok": False, "reason": "no_overlap_with_universe"}
    panel = pd.concat([base, pd.DataFrame(today)], ignore_index=True)
    dates = sorted(pd.to_datetime(panel["date"]).dt.strftime("%Y-%m-%d")
                   .unique())
    return panel, {
        "ok": True, "as_of_data": last, "as_of_quote": pct_time(day),
        "partial_day": True, "symbols": len(today), "dates": dates,
        "price_volume_only": True,
    }


def pct_time(day: str) -> str:
    return f"{day} 13:00"

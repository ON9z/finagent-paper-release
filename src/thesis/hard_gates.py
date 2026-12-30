# -*- coding: utf-8 -*-
"""Pure A-share hard gates missing from the legacy order validators.

These functions do not touch a database and never place orders.  They are
shared by the thesis harness and can later be wired into production behind a
default-off flag.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Any


def _violation(code: str, message: str, *, fix_hint: str = "",
               severity: str = "hard") -> dict:
    return {"gate_id": code, "code": code, "severity": severity,
            "message": message, "fix_hint": fix_hint,
            "source": "hard_gates"}


def check_session(ts: datetime | str | None, *,
                  calendar: Any = None) -> list[dict]:
    """A-share continuous session: 09:30-11:30 / 13:00-15:00."""
    if ts is None:
        return [_violation("session_missing", "缺少决策时间",
                           fix_hint="提供交易日时间戳")]
    if isinstance(ts, str):
        try:
            ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except ValueError:
            return [_violation("session_invalid", "决策时间不可解析")]
    day = ts.date()
    if calendar is not None:
        try:
            if calendar.is_fallback or not calendar.is_trading_day(day):
                return [_violation("non_trading_day", "非交易日",
                                   fix_hint="改用最近交易日")]
        except Exception:
            pass
    clock = ts.time()
    if time(9, 30) <= clock <= time(11, 30) or time(13, 0) <= clock <= time(15, 0):
        return []
    if time(9, 15) <= clock < time(9, 30):
        return [_violation("call_auction", "集合竞价阶段不可连续竞价下单",
                           fix_hint="等待 09:30 后")]
    return [_violation("outside_session", "不在连续交易时段",
                       fix_hint="09:30-11:30 / 13:00-15:00 下单")]


def check_tick(price: float, *, symbol: str = "",
               tick: float | None = None) -> list[dict]:
    if tick is None:
        # A-share stocks 0.01; ETFs/funds 0.001 (5/1/15/16/50/51 prefixes).
        s = str(symbol or "")
        tick = 0.001 if s[:2] in ("15", "16", "50", "51") or s[:1] == "5" else 0.01
    if price is None or price <= 0:
        return [_violation("price_invalid", "价格必须为正")]
    steps = round(price / tick, 8)
    if abs(steps - round(steps)) > 1e-6:
        return [_violation("tick_size", f"价格不是 {tick} 的整数倍",
                           fix_hint=f"按 {tick} 取整")]
    return []


def check_suspension(volume: float | None) -> list[dict]:
    if volume is None:
        return [_violation("quote_missing", "缺少成交量，无法确认可交易")]
    if volume <= 0:
        return [_violation("suspended", "停牌或无成交，不可交易")]
    return []


def check_participation(quantity: int, day_volume: float | None, *,
                        cap: float = 0.10) -> list[dict]:
    if day_volume is None or day_volume <= 0:
        return []
    if quantity > day_volume * cap:
        return [_violation(
            "participation_cap",
            f"下单量超过日成交量 {cap:.0%}",
            fix_hint=f"不超过 {int(day_volume * cap)} 股")]
    return []
